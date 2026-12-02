import json
import logging
from typing import Any

import yaml

from app.discovery.base import NormalizedEndpoint

logger = logging.getLogger("discovery.openapi")

OPENAPI_FILENAMES = {
    "openapi.json",
    "openapi.yaml",
    "openapi.yml",
    "swagger.json",
    "swagger.yaml",
    "swagger.yml",
}

MAX_SPEC_BYTES = 2_000_000  # 2 MB
MAX_REF_DEPTH = 10
SUPPORTED_HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}


def is_openapi_filename(path: str) -> bool:
    name = path.lower().rsplit("/", 1)[-1]
    return name in OPENAPI_FILENAMES


def _resolve_local_ref(
    ref: str,
    root_doc: dict[str, Any],
    visited: set[str] | None = None,
    depth: int = 0,
) -> Any:
    """Safely resolves local JSON Pointer (#/...) references without external HTTP fetching."""
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return None
    if depth >= MAX_REF_DEPTH:
        return None
    visited = visited or set()
    if ref in visited:
        return None
    visited = visited | {ref}

    parts = ref[2:].split("/")
    curr: Any = root_doc
    for part in parts:
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(curr, dict) and part in curr:
            curr = curr[part]
        else:
            return None

    if isinstance(curr, dict) and "$ref" in curr:
        return _resolve_local_ref(curr["$ref"], root_doc, visited, depth + 1)
    return curr


def _deref_obj(obj: Any, root_doc: dict[str, Any], depth: int = 0) -> Any:
    if depth >= MAX_REF_DEPTH:
        return obj
    if isinstance(obj, dict):
        if "$ref" in obj and isinstance(obj["$ref"], str):
            resolved = _resolve_local_ref(obj["$ref"], root_doc, depth=depth)
            if resolved is not None:
                return _deref_obj(resolved, root_doc, depth + 1)
            return {"$ref_unresolved": obj["$ref"]}
        return {k: _deref_obj(v, root_doc, depth + 1) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deref_obj(item, root_doc, depth + 1) for item in obj]
    return obj


def parse_openapi_spec(
    raw_content: str,
    source_file: str = "openapi.json",
    framework_hint: str = "OpenAPI",
) -> tuple[list[NormalizedEndpoint], list[str], list[str]]:
    """
    Parses an OpenAPI 3.x or Swagger 2.0 specification (JSON or YAML).
    Returns (endpoints, server_urls, warnings).
    """
    warnings: list[str] = []
    endpoints: list[NormalizedEndpoint] = []
    server_urls: list[str] = []

    if not raw_content or len(raw_content.encode("utf-8", errors="ignore")) > MAX_SPEC_BYTES:
        return [], [], [f"Specification '{source_file}' is empty or exceeds max size ({MAX_SPEC_BYTES} bytes)."]

    try:
        if source_file.lower().endswith(".json") or raw_content.lstrip().startswith("{"):
            spec = json.loads(raw_content)
        else:
            spec = yaml.safe_load(raw_content)
    except Exception as e:
        return [], [], [f"Failed to parse specification '{source_file}': {e}"]

    if not isinstance(spec, dict):
        return [], [], [f"Specification '{source_file}' is not a valid object."]

    is_openapi_3 = str(spec.get("openapi", "")).startswith("3.")
    is_swagger_2 = str(spec.get("swagger", "")).startswith("2.")
    if not (is_openapi_3 or is_swagger_2) or "paths" not in spec:
        return [], [], [f"'{source_file}' does not appear to be a valid OpenAPI 3.x or Swagger 2.0 specification."]

    # Extract server URLs
    base_path = ""
    if is_openapi_3:
        for srv in spec.get("servers", []) or []:
            if isinstance(srv, dict) and isinstance(srv.get("url"), str):
                url_str = srv["url"].strip()
                if url_str.startswith(("http://", "https://")):
                    server_urls.append(url_str)
                elif url_str.startswith("/"):
                    base_path = url_str.rstrip("/")
    elif is_swagger_2:
        host = spec.get("host")
        schemes = spec.get("schemes") or ["https"]
        base_path = (spec.get("basePath") or "").rstrip("/")
        if isinstance(host, str) and host.strip():
            server_urls.append(f"{schemes[0]}://{host.strip()}{base_path}")

    global_security = spec.get("security") or []
    security_schemes = (
        (spec.get("components") or {}).get("securitySchemes", {})
        if is_openapi_3
        else (spec.get("securityDefinitions") or {})
    )

    paths = spec.get("paths") or {}
    if not isinstance(paths, dict):
        return [], server_urls, [f"Invalid 'paths' block in '{source_file}'."]

    for raw_path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        full_path = f"{base_path}{raw_path}" if base_path and not raw_path.startswith(base_path) else raw_path
        path_level_params = path_item.get("parameters") or []

        for method, operation in path_item.items():
            if method.lower() not in SUPPORTED_HTTP_METHODS or not isinstance(operation, dict):
                continue

            # Merge path-level and operation-level parameters
            raw_params = list(path_level_params) + list(operation.get("parameters") or [])
            norm_params: list[dict[str, Any]] = []
            seen_param_keys: set[tuple[str, str]] = set()
            req_body_schema: dict[str, Any] | None = None

            for p in raw_params:
                p_resolved = _deref_obj(p, spec)
                if not isinstance(p_resolved, dict):
                    continue
                p_in = p_resolved.get("in", "query")
                p_name = p_resolved.get("name", "")
                if p_in == "body" and is_swagger_2:
                    req_body_schema = p_resolved.get("schema")
                    continue
                if not p_name or (p_in, p_name) in seen_param_keys:
                    continue
                seen_param_keys.add((p_in, p_name))
                p_schema = p_resolved.get("schema") if isinstance(p_resolved.get("schema"), dict) else {}
                norm_params.append({
                    "name": p_name,
                    "in": p_in,
                    "required": bool(p_resolved.get("required", p_in == "path")),
                    "type": p_schema.get("type", p_resolved.get("type", "string")),
                    "description": p_resolved.get("description"),
                })

            # OpenAPI 3 requestBody
            if is_openapi_3 and isinstance(operation.get("requestBody"), dict):
                rb = _deref_obj(operation["requestBody"], spec)
                content = rb.get("content") or {}
                if "application/json" in content:
                    req_body_schema = (content["application/json"] or {}).get("schema")
                elif content:
                    first_media = next(iter(content.values()))
                    if isinstance(first_media, dict):
                        req_body_schema = first_media.get("schema")

            # Responses & expected status codes
            responses = operation.get("responses") or {}
            expected_codes: list[int] = []
            resp_schemas: dict[str, Any] = {}
            for code_str, resp_obj in responses.items():
                try:
                    code_int = int(code_str)
                    if 100 <= code_int < 400:
                        expected_codes.append(code_int)
                except ValueError:
                    pass
                if isinstance(resp_obj, dict):
                    resp_resolved = _deref_obj(resp_obj, spec)
                    if is_openapi_3:
                        c = (resp_resolved.get("content") or {}).get("application/json", {})
                        if isinstance(c, dict) and "schema" in c:
                            resp_schemas[str(code_str)] = c["schema"]
                    elif is_swagger_2 and "schema" in resp_resolved:
                        resp_schemas[str(code_str)] = resp_resolved["schema"]

            if not expected_codes:
                expected_codes = [200]

            # Auth requirements
            op_security = operation.get("security") if "security" in operation else global_security
            auth_reqs: list[str] = []
            for sec_entry in op_security or []:
                if isinstance(sec_entry, dict):
                    for scheme_name in sec_entry.keys():
                        scheme_def = security_schemes.get(scheme_name, {})
                        s_type = scheme_def.get("type", scheme_name)
                        s_scheme = scheme_def.get("scheme", "")
                        label = f"{s_type}:{s_scheme}".strip(":") if s_scheme else str(s_type)
                        if label not in auth_reqs:
                            auth_reqs.append(label)

            endpoints.append(
                NormalizedEndpoint(
                    http_method=method.upper(),
                    path=full_path,
                    framework=framework_hint if framework_hint != "Unknown" else "OpenAPI",
                    discovery_method="OPENAPI",
                    confidence="HIGH",
                    operation_name=operation.get("operationId"),
                    summary=operation.get("summary"),
                    description=operation.get("description"),
                    tags=list(operation.get("tags") or []),
                    source_file=source_file,
                    source_line=None,
                    required_parameters=norm_params,
                    auth_requirements=auth_reqs,
                    request_body_schema=req_body_schema,
                    response_schemas=resp_schemas or None,
                    expected_status_codes=sorted(set(expected_codes)),
                )
            )

    return endpoints, list(dict.fromkeys(server_urls)), warnings
