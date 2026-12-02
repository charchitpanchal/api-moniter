import logging
from typing import Any

from app.discovery.ai_discovery import run_ai_assisted_discovery
from app.discovery.base import NormalizedEndpoint
from app.discovery.deployment_detector import detect_deployment_urls
from app.discovery.framework_detector import detect_framework
from app.discovery.openapi_parser import is_openapi_filename, parse_openapi_spec
from app.discovery.parsers.js_ts_parser import JsTsParser
from app.discovery.parsers.python_ast_parser import PythonAstParser
from app.discovery.parsers.spring_boot_parser import SpringBootParser

logger = logging.getLogger("discovery.engine")

MANIFEST_NAMES = {
    "requirements.txt",
    "pyproject.toml",
    "pipfile",
    "setup.py",
    "package.json",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "go.mod",
    "composer.json",
}

CONFIG_DOC_NAMES = {
    "readme.md",
    "render.yaml",
    "render.yml",
    "railway.json",
    "vercel.json",
    ".env.example",
}

SOURCE_EXTENSIONS = (".py", ".js", ".ts", ".mjs", ".cjs", ".java", ".kt")


def should_fetch_for_discovery(rel_path: str, backend_dir: str = "") -> bool:
    """Determines whether a file in the Git tree is needed for framework, OpenAPI, or static route analysis."""
    if backend_dir:
        norm_dir = backend_dir.strip("/") + "/"
        if not rel_path.startswith(norm_dir) and rel_path.lower() not in ("readme.md", "render.yaml", "railway.json", "vercel.json"):
            return False

    lower = rel_path.lower()
    filename = lower.rsplit("/", 1)[-1]
    if is_openapi_filename(rel_path) or filename in MANIFEST_NAMES or filename in CONFIG_DOC_NAMES or lower.endswith(".csproj"):
        return True
    if lower.endswith(SOURCE_EXTENSIONS):
        # Skip test files to avoid false positives from mock endpoints
        if "/tests/" in lower or "/test/" in lower or filename.startswith("test_") or filename.endswith((".test.ts", ".test.js", ".spec.ts", ".spec.js")):
            return False
        return True
    return False


async def run_discovery_pipeline(
    files: dict[str, str],
    all_tree_paths: list[str],
    backend_dir: str = "",
    deployed_openapi_content: str | None = None,
    use_ai_fallback: bool = False,
) -> dict[str, Any]:
    """
    Executes the full discovery pipeline on fetched repository files:
      1. Framework detection from manifests and tree
      2. OpenAPI / Swagger discovery (primary)
      3. Static AST / syntax analysis across extensible framework parsers
      4. Optional privacy-guarded AI fallback
      5. Deployment URL suggestion detection
      6. Normalization & deduplication by stable_id
    """
    warnings: list[str] = []
    manifest_files = {
        p: c for p, c in files.items()
        if p.lower().rsplit("/", 1)[-1] in MANIFEST_NAMES or p.lower().endswith(".csproj")
    }
    primary_framework, detected_frameworks = detect_framework(all_tree_paths, manifest_files)

    raw_endpoints: list[NormalizedEndpoint] = []
    openapi_servers: list[str] = []

    # 1. Deployed OpenAPI URL if explicitly provided
    if deployed_openapi_content:
        eps, srvs, warns = parse_openapi_spec(deployed_openapi_content, "deployed-openapi.json", primary_framework)
        raw_endpoints.extend(eps)
        openapi_servers.extend(srvs)
        warnings.extend(warns)

    # 2. Repository OpenAPI / Swagger specs
    for rel_path, content in files.items():
        if is_openapi_filename(rel_path):
            eps, srvs, warns = parse_openapi_spec(content, rel_path, primary_framework)
            raw_endpoints.extend(eps)
            openapi_servers.extend(srvs)
            warnings.extend(warns)

    # 3. Static source analysis (always run to capture routes + source file/line references)
    parsers = [PythonAstParser(), JsTsParser(), SpringBootParser()]
    static_endpoints: list[NormalizedEndpoint] = []
    for parser in parsers:
        eps, warns = parser.parse_files(files, backend_dir=backend_dir)
        static_endpoints.extend(eps)
        warnings.extend(warns)

    # Merge OpenAPI + Static: prefer OpenAPI contract details, enrich with static source_file/line if matching
    merged_by_key: dict[tuple[str, str], NormalizedEndpoint] = {}
    for ep in raw_endpoints:
        key = (ep.http_method.upper(), ep.path)
        merged_by_key[key] = ep

    for ep in static_endpoints:
        key = (ep.http_method.upper(), ep.path)
        if key in merged_by_key:
            # Enrich OpenAPI endpoint with exact source file & line
            if not merged_by_key[key].source_file:
                merged_by_key[key].source_file = ep.source_file
                merged_by_key[key].source_line = ep.source_line
        else:
            merged_by_key[key] = ep

    # 4. Optional AI-assisted fallback if enabled and few routes found
    if use_ai_fallback and len(merged_by_key) < 3:
        ai_eps, ai_warns = await run_ai_assisted_discovery(files, primary_framework, set(merged_by_key.keys()))
        warnings.extend(ai_warns)
        for ep in ai_eps:
            key = (ep.http_method.upper(), ep.path)
            if key not in merged_by_key:
                merged_by_key[key] = ep

    if primary_framework not in ("FastAPI", "Flask", "Express.js", "NestJS", "Next.js", "Spring Boot", "Unknown", "Python (FastAPI/Flask)"):
        warnings.append(
            f"Detected framework '{primary_framework}' has partial/OpenAPI-only support; static route coverage may be incomplete."
        )

    # 5. Finalize & deduplicate by stable_id
    finalized: list[dict[str, Any]] = []
    seen_stable: set[str] = set()
    for ep in merged_by_key.values():
        norm = ep.finalize(backend_dir=backend_dir)
        if norm["stable_id"] not in seen_stable:
            seen_stable.add(norm["stable_id"])
            finalized.append(norm)

    # 6. Deployment URL suggestions
    config_docs = {
        p: c for p, c in files.items()
        if p.lower().rsplit("/", 1)[-1] in CONFIG_DOC_NAMES
    }
    suggested_urls = detect_deployment_urls(openapi_servers, config_docs)

    return {
        "primary_framework": primary_framework,
        "detected_frameworks": detected_frameworks,
        "endpoints": finalized,
        "suggested_urls": suggested_urls,
        "warnings": list(dict.fromkeys(warnings)),
        "files_inspected": len(files),
    }
