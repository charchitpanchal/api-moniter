import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

SENSITIVE_PATH_KEYWORDS = (
    "payment",
    "checkout",
    "billing",
    "charge",
    "refund",
    "delete",
    "destroy",
    "reset",
    "password",
    "admin",
    "logout",
    "signout",
    "revoke",
    "transfer",
    "withdraw",
)

SAFE_READ_METHODS = {"GET", "HEAD"}


def normalize_endpoint_path(path: str) -> str:
    """Normalizes path slashes and trims trailing slash (except root '/')."""
    if not path:
        return "/"
    cleaned = re.sub(r"/{2,}", "/", path.strip())
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned
    if len(cleaned) > 1 and cleaned.endswith("/"):
        cleaned = cleaned[:-1]
    return cleaned


def join_paths(*parts: str) -> str:
    """Safely joins URL path segments without duplicate slashes."""
    non_empty = [p.strip("/") for p in parts if p and p.strip("/")]
    if not non_empty:
        return "/"
    return "/" + "/".join(non_empty)


def compute_stable_id(method: str, path: str, backend_dir: str = "") -> str:
    """Generates a deterministic SHA-256 identity so rescans update rather than duplicate."""
    norm = f"{method.upper()}:{normalize_endpoint_path(path)}:{backend_dir.strip('/')}"
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:40]


def extract_path_params(path: str) -> list[dict[str, Any]]:
    """Extracts path parameters from {id}, :id, [id], or <int:id> patterns."""
    params: list[dict[str, Any]] = []
    seen: set[str] = set()

    patterns = [
        r"\{([A-Za-z_][A-Za-z0-9_]*)\}",           # OpenAPI / FastAPI / Spring: {id}
        r"<(?:[A-Za-z_]+:)?([A-Za-z_][A-Za-z0-9_]*)>",  # Flask: <int:id> or <id>
        r":([A-Za-z_][A-Za-z0-9_]*)",              # Express / NestJS: :id
        r"\[\.\.\.([A-Za-z_][A-Za-z0-9_]*)\]",     # Next.js catch-all: [...slug]
        r"\[([A-Za-z_][A-Za-z0-9_]*)\]",           # Next.js dynamic: [id]
    ]
    for pat in patterns:
        for match in re.finditer(pat, path):
            name = match.group(1)
            if name not in seen:
                seen.add(name)
                params.append({
                    "name": name,
                    "in": "path",
                    "required": True,
                    "type": "string",
                })
    return params


def classify_endpoint_safety(method: str, path: str) -> tuple[bool, bool]:
    """
    Returns (is_sensitive, monitoring_eligible).
    GET/HEAD on non-sensitive paths are eligible by default;
    POST/PUT/PATCH/DELETE and sensitive paths require explicit review.
    """
    upper_method = method.upper()
    lower_path = path.lower()
    is_sensitive = any(kw in lower_path for kw in SENSITIVE_PATH_KEYWORDS)
    monitoring_eligible = (upper_method in SAFE_READ_METHODS) and not is_sensitive
    return is_sensitive, monitoring_eligible


@dataclass
class NormalizedEndpoint:
    http_method: str
    path: str
    framework: str
    discovery_method: str  # OPENAPI | STATIC_ANALYSIS | AI_ASSISTED | MANUAL
    confidence: str = "HIGH"  # HIGH | MEDIUM | LOW
    confidence_reason: str | None = None
    operation_name: str | None = None
    summary: str | None = None
    description: str | None = None
    tags: list[str] = field(default_factory=list)
    source_file: str | None = None
    source_line: int | None = None
    required_parameters: list[dict[str, Any]] = field(default_factory=list)
    auth_requirements: list[str] = field(default_factory=list)
    request_body_schema: dict[str, Any] | None = None
    response_schemas: dict[str, Any] | None = None
    expected_status_codes: list[int] = field(default_factory=lambda: [200])

    def finalize(self, backend_dir: str = "") -> dict[str, Any]:
        self.http_method = self.http_method.upper()
        self.path = normalize_endpoint_path(self.path)

        # Merge detected path parameters if not already present
        existing_names = {p.get("name") for p in self.required_parameters if isinstance(p, dict)}
        for p in extract_path_params(self.path):
            if p["name"] not in existing_names:
                self.required_parameters.append(p)

        is_sensitive, monitoring_eligible = classify_endpoint_safety(self.http_method, self.path)
        if self.confidence == "LOW":
            monitoring_eligible = False

        requires_configuration = any(
            p.get("required", False) for p in self.required_parameters if isinstance(p, dict)
        ) or len(self.auth_requirements) > 0

        return {
            "stable_id": compute_stable_id(self.http_method, self.path, backend_dir),
            "http_method": self.http_method,
            "path": self.path,
            "framework": self.framework,
            "operation_name": self.operation_name,
            "summary": self.summary,
            "description": self.description,
            "tags": self.tags,
            "source_file": self.source_file,
            "source_line": self.source_line,
            "required_parameters": self.required_parameters,
            "auth_requirements": self.auth_requirements,
            "request_body_schema": self.request_body_schema,
            "response_schemas": self.response_schemas,
            "expected_status_codes": self.expected_status_codes or [200],
            "discovery_method": self.discovery_method,
            "confidence": self.confidence,
            "confidence_reason": self.confidence_reason,
            "is_sensitive": is_sensitive,
            "monitoring_eligible": monitoring_eligible,
            "requires_configuration": requires_configuration,
        }


class FrameworkParser(ABC):
    """Extensible interface for framework-specific static source analyzers."""

    framework_name: str = "Unknown"

    @abstractmethod
    def parse_files(self, files: dict[str, str], backend_dir: str = "") -> tuple[list[NormalizedEndpoint], list[str]]:
        """
        Parses a mapping of {relative_file_path: file_content}.
        Returns (discovered_endpoints, scan_warnings).
        """
        raise NotImplementedError
