import json
import logging
import re
import time
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.encryption import decrypt_string
from app.core.ssrf import validate_url_safe, verify_connection_level_ip
from app.discovery.base import SAFE_READ_METHODS
from app.models.discovery import (
    ConnectedRepository,
    DeploymentEnvironment,
    DiscoveredEndpoint,
    EndpointMonitorLink,
)
from app.models.monitored_api import MonitoredApi
from app.models.user import User, UserRole
from app.repositories import api_repository

logger = logging.getLogger("services.discovery")


def get_owned_endpoint_or_404(db: Session, user: User, endpoint_id: int) -> tuple[DiscoveredEndpoint, ConnectedRepository]:
    ep = db.query(DiscoveredEndpoint).filter(DiscoveredEndpoint.id == endpoint_id).first()
    if not ep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Discovered endpoint not found.")
    repo = db.query(ConnectedRepository).filter(ConnectedRepository.id == ep.repository_id).first()
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent repository not found.")
    if repo.user_id != user.id and getattr(user, "role", None) != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this endpoint.")
    return ep, repo


def serialize_endpoint(db: Session, ep: DiscoveredEndpoint, repo: ConnectedRepository) -> dict[str, Any]:
    link = (
        db.query(EndpointMonitorLink)
        .filter(EndpointMonitorLink.discovered_endpoint_id == ep.id)
        .first()
    )
    return {
        "id": ep.id,
        "repository_id": ep.repository_id,
        "repository_name": repo.full_name,
        "repository_url": repo.html_url,
        "branch": repo.selected_branch,
        "stable_id": ep.stable_id,
        "commit_sha": ep.commit_sha,
        "http_method": ep.http_method,
        "path": ep.path,
        "framework": ep.framework,
        "operation_name": ep.operation_name,
        "summary": ep.summary,
        "description": ep.description,
        "tags": ep.tags,
        "source_file": ep.source_file,
        "source_line": ep.source_line,
        "required_parameters": ep.required_parameters,
        "auth_requirements": ep.auth_requirements,
        "request_body_schema": ep.request_body_schema,
        "response_schemas": ep.response_schemas,
        "expected_status_codes": ep.expected_status_codes,
        "discovery_method": ep.discovery_method.value if hasattr(ep.discovery_method, "value") else str(ep.discovery_method),
        "confidence": ep.confidence.value if hasattr(ep.confidence, "value") else str(ep.confidence),
        "confidence_reason": ep.confidence_reason,
        "is_sensitive": ep.is_sensitive,
        "monitoring_eligible": ep.monitoring_eligible,
        "requires_configuration": ep.requires_configuration,
        "latest_source_status": ep.latest_source_status.value if hasattr(ep.latest_source_status, "value") else str(ep.latest_source_status),
        "custom_config": ep.custom_config,
        "is_monitored": link is not None,
        "monitored_api_id": link.monitored_api_id if link else None,
        "discovered_at": ep.discovered_at,
        "updated_at": ep.updated_at,
    }


def _resolve_target_url(
    base_url: str,
    endpoint_path: str,
    path_params: dict[str, str] | None = None,
    query_params: dict[str, str] | None = None,
) -> tuple[str, list[str]]:
    """
    Substitutes path parameters cleanly, avoids duplicate slashes, and appends query params.
    Returns (full_url, missing_required_path_params).
    """
    resolved_path = endpoint_path
    path_params = path_params or {}
    missing: list[str] = []

    # Replace {param}, :param, [param], <int:param>
    def _sub(match: re.Match) -> str:
        name = match.group(1)
        val = path_params.get(name)
        if val is None or str(val).strip() == "":
            missing.append(name)
            return match.group(0)
        return str(val).strip("/")

    resolved_path = re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", _sub, resolved_path)
    resolved_path = re.sub(r"<(?:[A-Za-z_]+:)?([A-Za-z_][A-Za-z0-9_]*)>", _sub, resolved_path)
    resolved_path = re.sub(r":([A-Za-z_][A-Za-z0-9_]*)", _sub, resolved_path)
    resolved_path = re.sub(r"\[\.\.\.([A-Za-z_][A-Za-z0-9_]*)\]", _sub, resolved_path)
    resolved_path = re.sub(r"\[([A-Za-z_][A-Za-z0-9_]*)\]", _sub, resolved_path)

    clean_base = base_url.rstrip("/")
    clean_path = "/" + resolved_path.lstrip("/")
    full_url = f"{clean_base}{clean_path}"

    if query_params:
        filtered_q = {k: v for k, v in query_params.items() if v is not None and str(v) != ""}
        if filtered_q:
            full_url = f"{full_url}?{urlencode(filtered_q)}"

    return full_url, missing


def _build_env_headers(env: DeploymentEnvironment | None, extra_headers: dict[str, str] | None = None) -> dict[str, str]:
    headers: dict[str, str] = {}
    if env and env.encrypted_auth_config and env.auth_type != "none":
        try:
            auth_cfg = json.loads(decrypt_string(env.encrypted_auth_config))
            if env.auth_type == "bearer" and auth_cfg.get("token"):
                headers["Authorization"] = f"Bearer {auth_cfg['token']}"
            elif env.auth_type == "api_key" and auth_cfg.get("header_name") and auth_cfg.get("api_key"):
                headers[auth_cfg["header_name"]] = auth_cfg["api_key"]
            elif env.auth_type == "basic" and auth_cfg.get("header_value"):
                headers["Authorization"] = f"Basic {auth_cfg['header_value']}"
            elif env.auth_type == "custom":
                for k, v in auth_cfg.items():
                    headers[k] = v
        except Exception:
            pass
    if extra_headers:
        headers.update(extra_headers)
    return headers


def _enforce_safe_execution(ep: DiscoveredEndpoint, authorize_unsafe: bool) -> None:
    is_unsafe_method = ep.http_method.upper() not in SAFE_READ_METHODS
    if (is_unsafe_method or ep.is_sensitive) and not authorize_unsafe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Endpoint {ep.http_method} {ep.path} is classified as state-changing or sensitive. "
                "Explicit authorization (authorize_unsafe_method=true) is required."
            ),
        )


async def test_discovered_endpoint(
    db: Session,
    ep: DiscoveredEndpoint,
    repo: ConnectedRepository,
    env: DeploymentEnvironment | None,
    base_url_override: str | None = None,
    path_params: dict[str, str] | None = None,
    query_params: dict[str, str] | None = None,
    extra_headers: dict[str, str] | None = None,
    request_body: dict[str, Any] | None = None,
    expected_status_code: int | None = None,
    authorize_unsafe_method: bool = False,
) -> dict[str, Any]:
    cfg = ep.custom_config or {}
    auth_unsafe = authorize_unsafe_method or bool(cfg.get("authorize_unsafe_method", False))
    _enforce_safe_execution(ep, auth_unsafe)

    target_base = base_url_override or (env.base_url if env else None)
    if not target_base:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A confirmed deployment base URL or environment is required to test this endpoint.",
        )

    eff_path_params = {**(cfg.get("path_params") or {}), **(path_params or {})}
    eff_query_params = {**(cfg.get("query_params") or {}), **(query_params or {})}
    full_url, missing = _resolve_target_url(target_base, ep.path, eff_path_params, eff_query_params)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Missing required path parameters: {', '.join(missing)}. Please configure them first.",
        )

    safe_url = validate_url_safe(full_url)
    headers = _build_env_headers(env, {**(cfg.get("headers") or {}), **(extra_headers or {})})
    body = request_body if request_body is not None else cfg.get("request_body")
    exp_code = expected_status_code or cfg.get("expected_status_code") or (ep.expected_status_codes[0] if ep.expected_status_codes else 200)

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
            resp = await client.request(
                method=ep.http_method.upper(),
                url=safe_url,
                headers=headers or None,
                json=body if ep.http_method.upper() in ("POST", "PUT", "PATCH") and body else None,
            )
            verify_connection_level_ip(resp)
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "success": resp.status_code == exp_code,
                "status_code": resp.status_code,
                "expected_status_code": exp_code,
                "response_time_ms": latency_ms,
                "tested_url": safe_url,
                "error_message": None if resp.status_code == exp_code else f"Expected {exp_code}, got {resp.status_code}",
            }
    except HTTPException:
        raise
    except Exception as e:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "success": False,
            "status_code": None,
            "expected_status_code": exp_code,
            "response_time_ms": latency_ms,
            "tested_url": safe_url,
            "error_message": str(e),
        }


def create_monitor_from_endpoint(
    db: Session,
    user: User,
    ep: DiscoveredEndpoint,
    repo: ConnectedRepository,
    env: DeploymentEnvironment,
    monitoring_interval: int = 60,
    timeout: int = 5,
    expected_status_code: int | None = None,
    failure_threshold: int = 3,
    latency_threshold_ms: int = 2000,
    authorize_unsafe_method: bool = False,
) -> tuple[MonitoredApi, bool]:
    """
    Idempotently creates a MonitoredApi from a DiscoveredEndpoint + DeploymentEnvironment.
    Returns (MonitoredApi, created_new_bool).
    """
    existing_link = (
        db.query(EndpointMonitorLink)
        .filter(
            EndpointMonitorLink.discovered_endpoint_id == ep.id,
            EndpointMonitorLink.deployment_environment_id == env.id,
        )
        .first()
    )
    if existing_link:
        existing_api = db.query(MonitoredApi).filter(MonitoredApi.id == existing_link.monitored_api_id).first()
        if existing_api:
            return existing_api, False

    cfg = ep.custom_config or {}
    auth_unsafe = authorize_unsafe_method or bool(cfg.get("authorize_unsafe_method", False))
    _enforce_safe_execution(ep, auth_unsafe)

    full_url, missing = _resolve_target_url(
        env.base_url,
        ep.path,
        cfg.get("path_params"),
        cfg.get("query_params"),
    )
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Endpoint '{ep.http_method} {ep.path}' has unresolved path parameters: {', '.join(missing)}.",
        )

    safe_url = validate_url_safe(full_url)
    headers = _build_env_headers(env, cfg.get("headers"))
    exp_code = expected_status_code or cfg.get("expected_status_code") or (ep.expected_status_codes[0] if ep.expected_status_codes else 200)

    # Duplicate check by user + method + url
    dup_api = (
        db.query(MonitoredApi)
        .filter(
            MonitoredApi.user_id == user.id,
            MonitoredApi.url == safe_url,
            MonitoredApi.method == ep.http_method.upper(),
        )
        .first()
    )
    if dup_api:
        link = EndpointMonitorLink(
            discovered_endpoint_id=ep.id,
            deployment_environment_id=env.id,
            monitored_api_id=dup_api.id,
            activation_status="ACTIVE" if dup_api.active else "PAUSED",
        )
        db.add(link)
        db.commit()
        return dup_api, False

    monitor_name = f"[{repo.name}:{env.name}] {ep.http_method} {ep.path}"[:150]
    api = api_repository.create_api(
        db,
        user.id,
        {
            "name": monitor_name,
            "url": safe_url,
            "method": ep.http_method.upper(),
            "expected_status_code": exp_code,
            "monitoring_interval": monitoring_interval,
            "timeout": timeout,
            "failure_threshold": failure_threshold,
            "latency_threshold_ms": latency_threshold_ms,
            "active": True,
            "headers": headers or None,
            "request_body": cfg.get("request_body"),
        },
    )

    link = EndpointMonitorLink(
        discovered_endpoint_id=ep.id,
        deployment_environment_id=env.id,
        monitored_api_id=api.id,
        activation_status="ACTIVE",
    )
    db.add(link)
    db.commit()
    return api, True
