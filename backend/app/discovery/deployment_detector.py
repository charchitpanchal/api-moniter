import json
import re
from urllib.parse import urlparse


URL_REGEX = re.compile(r"https?://[A-Za-z0-9.-]+(?::\d+)?(?:/[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=-]*)?")

IGNORED_HOSTS = {
    "github.com",
    "www.github.com",
    "raw.githubusercontent.com",
    "shields.io",
    "img.shields.io",
    "badge.fury.io",
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "example.com",
    "api.example.com",
    "docs.python.org",
    "fastapi.tiangolo.com",
    "expressjs.com",
    "spring.io",
    "nodejs.org",
}


def detect_deployment_urls(
    openapi_servers: list[str],
    config_files: dict[str, str],
) -> list[dict[str, str]]:
    """
    Collects candidate deployment base URLs from OpenAPI servers, READMEs,
    and public deployment configs (render.yaml, railway.json, vercel.json, .env.example).
    Never reads private .env files. Returns suggestions for user confirmation.
    """
    suggestions: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    def _add(url: str, source: str):
        cleaned = url.strip().rstrip(".,;)\"'`/")
        parsed = urlparse(cleaned)
        host = (parsed.hostname or "").lower()
        if not host or host in IGNORED_HOSTS or "." not in host:
            return
        if parsed.scheme not in ("http", "https"):
            return
        base = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")
        if base not in seen_urls:
            seen_urls.add(base)
            suggestions.append({"url": base, "source": source})

    for srv in openapi_servers:
        _add(srv, "OpenAPI servers")

    for path, content in config_files.items():
        lower = path.lower().rsplit("/", 1)[-1]
        if lower in ("readme.md", "render.yaml", "render.yml", "railway.json", "vercel.json", ".env.example"):
            for match in URL_REGEX.findall(content):
                if any(
                    hint in match.lower()
                    for hint in ("onrender.com", "up.railway.app", "vercel.app", "herokuapp.com", "fly.dev", "api.")
                ) or lower != "readme.md":
                    _add(match, path)

    return suggestions[:10]
