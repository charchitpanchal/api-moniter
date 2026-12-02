import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.cache.client import redis_client
from app.core.encryption import encrypt_string
from app.core.ssrf import validate_url_safe, verify_connection_level_ip
from app.db.database import SessionLocal
from app.discovery.engine import run_discovery_pipeline, should_fetch_for_discovery
from app.models.discovery import (
    ConfidenceLevel,
    ConnectedRepository,
    DeploymentEnvironment,
    DiscoveredEndpoint,
    DiscoveryMethod,
    EndpointChangeType,
    EndpointMonitorLink,
    EndpointVersion,
    GitHubInstallation,
    RepositoryScan,
    ScanStatus,
)
from app.models.notification import Notification, NotificationType
from app.models.user import User, UserRole
from app.services.github_client import GitHubClient, parse_github_url

logger = logging.getLogger("services.repository")

MAX_FILES_TO_FETCH = 80
_scan_semaphore = asyncio.Semaphore(3)
_active_scan_tasks: dict[int, asyncio.Task] = {}


def get_owned_repository_or_404(db: Session, user: User, repo_id: int) -> ConnectedRepository:
    repo = db.query(ConnectedRepository).filter(ConnectedRepository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found.")
    if repo.user_id != user.id and getattr(user, "role", None) != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not own this repository.")
    return repo


def _serialize_repository(db: Session, repo: ConnectedRepository) -> dict[str, Any]:
    endpoints = db.query(DiscoveredEndpoint).filter(DiscoveredEndpoint.repository_id == repo.id).all()
    ep_ids = [e.id for e in endpoints]
    monitored_count = 0
    if ep_ids:
        monitored_count = (
            db.query(EndpointMonitorLink)
            .filter(EndpointMonitorLink.discovered_endpoint_id.in_(ep_ids))
            .count()
        )
    pending_review = sum(
        1
        for e in endpoints
        if e.confidence == ConfidenceLevel.LOW or e.latest_source_status == EndpointChangeType.REQUIRES_REVIEW
    )
    latest_scan = (
        db.query(RepositoryScan)
        .filter(RepositoryScan.repository_id == repo.id)
        .order_by(RepositoryScan.started_at.desc())
        .first()
    )
    return {
        "id": repo.id,
        "user_id": repo.user_id,
        "installation_id": repo.installation_id,
        "github_repo_id": repo.github_repo_id,
        "owner": repo.owner,
        "name": repo.name,
        "full_name": repo.full_name,
        "html_url": repo.html_url,
        "visibility": repo.visibility,
        "default_branch": repo.default_branch,
        "selected_branch": repo.selected_branch,
        "backend_directory": repo.backend_directory,
        "language": repo.language,
        "detected_framework": repo.detected_framework,
        "sync_enabled": repo.sync_enabled,
        "sync_status": repo.sync_status,
        "auto_monitor_policy": repo.auto_monitor_policy,
        "notification_prefs": repo.notification_prefs,
        "latest_source_commit": repo.latest_source_commit,
        "last_scanned_commit": repo.last_scanned_commit,
        "last_scan_at": repo.last_scan_at,
        "discovered_count": len(endpoints),
        "monitored_count": monitored_count,
        "pending_review_count": pending_review,
        "latest_scan_status": latest_scan.status.value if latest_scan else None,
        "created_at": repo.created_at,
        "updated_at": repo.updated_at,
    }


def _create_repo_notification(db: Session, user_id: int, title: str, message: str, link: str = "/repositories"):
    try:
        notif = Notification(
            user_id=user_id,
            title=title[:200],
            message=message[:1000],
            type=NotificationType.SYSTEM,
            link=link,
        )
        db.add(notif)
        db.commit()
    except Exception as e:
        logger.warning(f"Failed to persist repository notification: {e}")


async def import_public_repository(
    db: Session,
    user: User,
    url: str,
    branch: str | None = None,
    backend_directory: str = "",
) -> ConnectedRepository:
    owner, repo_name = parse_github_url(url)
    existing = (
        db.query(ConnectedRepository)
        .filter(
            ConnectedRepository.user_id == user.id,
            ConnectedRepository.owner == owner,
            ConnectedRepository.name == repo_name,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Repository '{owner}/{repo_name}' is already connected to your account.",
        )

    gh = GitHubClient()
    meta = await gh.get_repository(owner, repo_name)

    if meta.get("private"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This repository is private. Please connect it via the GitHub App integration.",
        )

    default_branch = meta.get("default_branch") or "main"
    selected_branch = branch or default_branch

    repo = ConnectedRepository(
        user_id=user.id,
        github_repo_id=meta.get("id"),
        owner=owner,
        name=repo_name,
        full_name=meta.get("full_name") or f"{owner}/{repo_name}",
        html_url=meta.get("html_url") or f"https://github.com/{owner}/{repo_name}",
        visibility="public",
        default_branch=default_branch,
        selected_branch=selected_branch,
        backend_directory=backend_directory.strip("/"),
        language=meta.get("language"),
        sync_enabled=True,
        sync_status="CONNECTED",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)

    _create_repo_notification(
        db,
        user.id,
        f"Repository Connected: {repo.full_name}",
        f"Connected public repository {repo.full_name} (branch: {repo.selected_branch}).",
        f"/repositories",
    )
    return repo


def create_or_update_environment(
    db: Session,
    repo: ConnectedRepository,
    name: str,
    base_url: str,
    auth_type: str = "none",
    auth_config: dict[str, str] | None = None,
    is_confirmed: bool = True,
    confirmed_commit: str | None = None,
    monitoring_preferences: dict[str, Any] | None = None,
) -> DeploymentEnvironment:
    safe_url = validate_url_safe(base_url).rstrip("/")

    env = (
        db.query(DeploymentEnvironment)
        .filter(DeploymentEnvironment.repository_id == repo.id, DeploymentEnvironment.name == name)
        .first()
    )
    encrypted_auth = encrypt_string(json.dumps(auth_config)) if auth_config else None

    if env:
        env.base_url = safe_url
        env.auth_type = auth_type
        if encrypted_auth is not None:
            env.encrypted_auth_config = encrypted_auth
        env.is_confirmed = is_confirmed
        if confirmed_commit is not None:
            env.confirmed_commit = confirmed_commit
        if monitoring_preferences is not None:
            env.monitoring_preferences = monitoring_preferences
    else:
        env = DeploymentEnvironment(
            repository_id=repo.id,
            name=name,
            base_url=safe_url,
            auth_type=auth_type,
            encrypted_auth_config=encrypted_auth,
            is_confirmed=is_confirmed,
            confirmed_commit=confirmed_commit or repo.last_scanned_commit,
            monitoring_preferences=monitoring_preferences,
        )
        db.add(env)

    db.commit()
    db.refresh(env)
    return env


def create_scan_record(
    db: Session,
    repo: ConnectedRepository,
    branch: str | None = None,
    trigger_type: str = "MANUAL",
) -> RepositoryScan:
    scan = RepositoryScan(
        repository_id=repo.id,
        branch=branch or repo.selected_branch,
        status=ScanStatus.QUEUED,
        trigger_type=trigger_type,
        started_at=datetime.now(timezone.utc),
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)
    return scan


async def _fetch_deployed_openapi(url: str) -> str | None:
    safe_url = validate_url_safe(url)
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
            resp = await client.get(safe_url)
            verify_connection_level_ip(resp)
            if resp.status_code == 200 and len(resp.content) <= 2_000_000:
                return resp.text
    except Exception as e:
        logger.warning(f"Failed to fetch deployed OpenAPI URL '{url}': {e}")
    return None


async def execute_repository_scan(
    scan_id: int,
    backend_directory_override: str | None = None,
    use_ai_fallback: bool = False,
    deployed_openapi_url: str | None = None,
):
    """Background task that fetches repository files via GitHub API and runs the discovery engine."""
    async with _scan_semaphore:
        db = SessionLocal()
        try:
            scan = db.query(RepositoryScan).filter(RepositoryScan.id == scan_id).first()
            if not scan or scan.status == ScanStatus.CANCELLED:
                return

            repo = db.query(ConnectedRepository).filter(ConnectedRepository.id == scan.repository_id).first()
            if not repo:
                return

            scan.status = ScanStatus.RUNNING
            repo.sync_status = "SCANNING"
            db.commit()

            gh_inst_id = None
            if repo.installation_id:
                inst = db.query(GitHubInstallation).filter(GitHubInstallation.id == repo.installation_id).first()
                if inst and inst.status == "ACTIVE":
                    gh_inst_id = inst.installation_id

            gh = GitHubClient(installation_id=gh_inst_id)
            branch_data = await gh.get_branch_commit(repo.owner, repo.name, scan.branch)
            commit_sha = (branch_data.get("commit") or {}).get("sha")
            tree_sha = ((branch_data.get("commit") or {}).get("commit") or {}).get("tree", {}).get("sha") or commit_sha

            scan.commit_sha = commit_sha
            repo.latest_source_commit = commit_sha
            db.commit()

            tree_items = await gh.get_tree(repo.owner, repo.name, tree_sha, recursive=True)
            all_paths = [item["path"] for item in tree_items]

            backend_dir = (
                backend_directory_override.strip("/")
                if backend_directory_override is not None
                else repo.backend_directory
            )

            target_paths = [p for p in all_paths if should_fetch_for_discovery(p, backend_dir)][:MAX_FILES_TO_FETCH]

            # Fetch files concurrently with bounded semaphore
            fetch_sem = asyncio.Semaphore(8)

            async def _fetch_one(p: str) -> tuple[str, str | None]:
                async with fetch_sem:
                    content = await gh.get_file_content(repo.owner, repo.name, p, commit_sha or scan.branch)
                    return p, content

            fetched_pairs = await asyncio.gather(*[_fetch_one(p) for p in target_paths])
            files_map = {p: c for p, c in fetched_pairs if c is not None}

            deployed_openapi_content = None
            if deployed_openapi_url:
                deployed_openapi_content = await _fetch_deployed_openapi(deployed_openapi_url)

            result = await run_discovery_pipeline(
                files=files_map,
                all_tree_paths=all_paths,
                backend_dir=backend_dir,
                deployed_openapi_content=deployed_openapi_content,
                use_ai_fallback=use_ai_fallback,
            )

            # Re-check cancellation before persisting
            db.refresh(scan)
            if scan.status == ScanStatus.CANCELLED:
                repo.sync_status = "IDLE"
                db.commit()
                return

            discovered_list = result["endpoints"]
            existing_eps = (
                db.query(DiscoveredEndpoint)
                .filter(DiscoveredEndpoint.repository_id == repo.id)
                .all()
            )
            existing_by_stable = {e.stable_id: e for e in existing_eps}
            seen_stable: set[str] = set()

            new_count = 0
            modified_count = 0
            removed_count = 0

            for ep_data in discovered_list:
                sid = ep_data["stable_id"]
                seen_stable.add(sid)

                curr_snapshot = {
                    "http_method": ep_data["http_method"],
                    "path": ep_data["path"],
                    "required_parameters": ep_data["required_parameters"],
                    "auth_requirements": ep_data["auth_requirements"],
                    "expected_status_codes": ep_data["expected_status_codes"],
                    "request_body_schema": ep_data["request_body_schema"],
                }

                if sid not in existing_by_stable:
                    new_ep = DiscoveredEndpoint(
                        repository_id=repo.id,
                        stable_id=sid,
                        commit_sha=commit_sha,
                        http_method=ep_data["http_method"],
                        path=ep_data["path"],
                        framework=ep_data["framework"],
                        operation_name=ep_data["operation_name"],
                        summary=ep_data["summary"],
                        description=ep_data["description"],
                        tags=ep_data["tags"],
                        source_file=ep_data["source_file"],
                        source_line=ep_data["source_line"],
                        required_parameters=ep_data["required_parameters"],
                        auth_requirements=ep_data["auth_requirements"],
                        request_body_schema=ep_data["request_body_schema"],
                        response_schemas=ep_data["response_schemas"],
                        expected_status_codes=ep_data["expected_status_codes"],
                        discovery_method=DiscoveryMethod(ep_data["discovery_method"]),
                        confidence=ConfidenceLevel(ep_data["confidence"]),
                        confidence_reason=ep_data["confidence_reason"],
                        is_sensitive=ep_data["is_sensitive"],
                        monitoring_eligible=ep_data["monitoring_eligible"],
                        requires_configuration=ep_data["requires_configuration"],
                        latest_source_status=EndpointChangeType.ADDED,
                    )
                    db.add(new_ep)
                    db.flush()
                    db.add(
                        EndpointVersion(
                            discovered_endpoint_id=new_ep.id,
                            scan_id=scan.id,
                            commit_sha=commit_sha,
                            change_type=EndpointChangeType.ADDED,
                            previous_config=None,
                            current_config=curr_snapshot,
                        )
                    )
                    new_count += 1
                else:
                    ex = existing_by_stable[sid]
                    prev_snapshot = {
                        "http_method": ex.http_method,
                        "path": ex.path,
                        "required_parameters": ex.required_parameters,
                        "auth_requirements": ex.auth_requirements,
                        "expected_status_codes": ex.expected_status_codes,
                        "request_body_schema": ex.request_body_schema,
                    }
                    changed = prev_snapshot != curr_snapshot
                    needs_review = changed and (
                        ex.auth_requirements != ep_data["auth_requirements"]
                        or ex.required_parameters != ep_data["required_parameters"]
                    )
                    change_type = (
                        EndpointChangeType.REQUIRES_REVIEW
                        if needs_review
                        else (EndpointChangeType.MODIFIED if changed else EndpointChangeType.UNCHANGED)
                    )
                    ex.commit_sha = commit_sha
                    ex.framework = ep_data["framework"]
                    ex.operation_name = ep_data["operation_name"]
                    ex.summary = ep_data["summary"]
                    ex.description = ep_data["description"]
                    ex.source_file = ep_data["source_file"]
                    ex.source_line = ep_data["source_line"]
                    ex.required_parameters = ep_data["required_parameters"]
                    ex.auth_requirements = ep_data["auth_requirements"]
                    ex.request_body_schema = ep_data["request_body_schema"]
                    ex.response_schemas = ep_data["response_schemas"]
                    ex.expected_status_codes = ep_data["expected_status_codes"]
                    ex.discovery_method = DiscoveryMethod(ep_data["discovery_method"])
                    ex.confidence = ConfidenceLevel(ep_data["confidence"])
                    ex.confidence_reason = ep_data["confidence_reason"]
                    ex.requires_configuration = ep_data["requires_configuration"]
                    ex.latest_source_status = change_type
                    if changed:
                        modified_count += 1
                        db.add(
                            EndpointVersion(
                                discovered_endpoint_id=ex.id,
                                scan_id=scan.id,
                                commit_sha=commit_sha,
                                change_type=change_type,
                                previous_config=prev_snapshot,
                                current_config=curr_snapshot,
                            )
                        )

            # Mark endpoints no longer present in source as REMOVED (do not delete monitor history!)
            for sid, ex in existing_by_stable.items():
                if sid not in seen_stable and ex.latest_source_status != EndpointChangeType.REMOVED:
                    ex.latest_source_status = EndpointChangeType.REMOVED
                    removed_count += 1
                    db.add(
                        EndpointVersion(
                            discovered_endpoint_id=ex.id,
                            scan_id=scan.id,
                            commit_sha=commit_sha,
                            change_type=EndpointChangeType.REMOVED,
                            previous_config={"http_method": ex.http_method, "path": ex.path},
                            current_config=None,
                        )
                    )

            scan.detected_framework = result["primary_framework"]
            scan.files_inspected = result["files_inspected"]
            scan.endpoints_discovered = len(discovered_list)
            scan.new_count = new_count
            scan.modified_count = modified_count
            scan.removed_count = removed_count
            scan.warnings = result["warnings"]
            scan.suggested_urls = result["suggested_urls"]
            scan.status = ScanStatus.PARTIAL if result["warnings"] and not discovered_list else ScanStatus.COMPLETED
            scan.completed_at = datetime.now(timezone.utc)

            repo.detected_framework = result["primary_framework"]
            repo.last_scanned_commit = commit_sha
            repo.last_scan_at = scan.completed_at
            repo.sync_status = "SYNCED"
            db.commit()

            _create_repo_notification(
                db,
                repo.user_id,
                f"Scan Completed: {repo.full_name}",
                f"Discovered {len(discovered_list)} APIs ({new_count} new, {modified_count} modified, {removed_count} removed). Framework: {result['primary_framework']}.",
                "/discovery",
            )
        except Exception as e:
            logger.exception(f"Repository scan {scan_id} failed: {e}")
            try:
                scan = db.query(RepositoryScan).filter(RepositoryScan.id == scan_id).first()
                if scan:
                    scan.status = ScanStatus.FAILED
                    scan.error_message = str(e)[:1000]
                    scan.completed_at = datetime.now(timezone.utc)
                    repo = db.query(ConnectedRepository).filter(ConnectedRepository.id == scan.repository_id).first()
                    if repo:
                        repo.sync_status = "ERROR"
                        _create_repo_notification(
                            db,
                            repo.user_id,
                            f"Scan Failed: {repo.full_name}",
                            f"Repository scan encountered an error: {str(e)[:300]}",
                            "/repositories",
                        )
                    db.commit()
            except Exception:
                pass
        finally:
            _active_scan_tasks.pop(scan_id, None)
            db.close()


def schedule_background_scan(
    scan_id: int,
    backend_directory_override: str | None = None,
    use_ai_fallback: bool = False,
    deployed_openapi_url: str | None = None,
):
    task = asyncio.create_task(
        execute_repository_scan(
            scan_id=scan_id,
            backend_directory_override=backend_directory_override,
            use_ai_fallback=use_ai_fallback,
            deployed_openapi_url=deployed_openapi_url,
        )
    )
    _active_scan_tasks[scan_id] = task
