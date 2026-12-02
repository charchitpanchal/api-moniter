import base64
import json
import logging
import re
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException, status
from jose import jwt

from app.cache.client import redis_client
from app.core.config import settings

logger = logging.getLogger("github.client")

GITHUB_API_BASE = "https://api.github.com"

# Safety limits for repository scanning
MAX_REPO_SIZE_KB = 250_000  # 250 MB
MAX_TREE_FILES = 2000
MAX_FILE_BYTES = 512_000  # 500 KB per file

SKIP_DIRS = (
    "node_modules/",
    "vendor/",
    "dist/",
    "build/",
    ".venv/",
    "venv/",
    "__pycache__/",
    ".git/",
    "target/",
    ".next/",
    "coverage/",
)

BINARY_OR_SECRET_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".webp",
    ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".pdf", ".zip", ".tar", ".gz", ".rar", ".7z",
    ".exe", ".dll", ".so", ".dylib", ".jar", ".war", ".class", ".pyc",
    ".mp4", ".mp3", ".wav", ".avi", ".mov",
    ".db", ".sqlite", ".sqlite3", ".pem", ".key", ".p12", ".pfx",
)

SECRET_FILENAMES = {
    ".env", ".env.local", ".env.production", ".env.development",
    "id_rsa", "id_ed25519", "credentials.json", "service-account.json",
}


def parse_github_url(url: str) -> tuple[str, str]:
    """
    Validates and extracts (owner, repo_name) from a GitHub repository URL.
    Supports:
      - https://github.com/owner/repo
      - https://github.com/owner/repo.git
      - https://github.com/owner/repo/tree/main
    """
    if not url or not isinstance(url, str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GitHub repository URL is required.",
        )

    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)

    if parsed.scheme not in ("http", "https") or parsed.netloc.lower() not in ("github.com", "www.github.com"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid GitHub URL. Expected format: https://github.com/owner/repository",
        )

    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GitHub URL must include both owner and repository name.",
        )

    owner = parts[0]
    repo = parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]

    valid_slug = re.compile(r"^[A-Za-z0-9._-]+$")
    if not valid_slug.match(owner) or not valid_slug.match(repo):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Repository owner or name contains invalid characters.",
        )

    return owner, repo


def is_safe_repo_path(path: str) -> bool:
    """Prevents path traversal, binary files, secret files, and dependency directories."""
    if not path or path.startswith("/") or ".." in path.split("/"):
        return False
    lower = path.lower()
    if any(lower.startswith(d) or f"/{d}" in lower for d in SKIP_DIRS):
        return False
    filename = lower.rsplit("/", 1)[-1]
    if filename in SECRET_FILENAMES or (filename.startswith(".env.") and filename != ".env.example"):
        return False
    if lower.endswith(BINARY_OR_SECRET_EXTENSIONS):
        return False
    return True


class GitHubAppAuth:
    """Generates short-lived GitHub App JWTs and installation access tokens."""

    @staticmethod
    def is_configured() -> bool:
        return bool(settings.github_app_id and settings.github_app_private_key)

    @staticmethod
    def create_app_jwt() -> str:
        if not GitHubAppAuth.is_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="GitHub App credentials are not configured on the server.",
            )
        now = int(time.time())
        payload = {
            "iat": now - 60,
            "exp": now + (9 * 60),
            "iss": settings.github_app_id,
        }
        private_key = settings.github_app_private_key.replace("\\n", "\n")
        return jwt.encode(payload, private_key, algorithm="RS256")

    @staticmethod
    async def get_installation_token(installation_id: int) -> str:
        cache_key = f"github:inst_token:{installation_id}"
        try:
            cached = await redis_client.get(cache_key)
            if cached:
                return cached
        except Exception:
            pass

        app_jwt = GitHubAppAuth.create_app_jwt()
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{GITHUB_API_BASE}/app/installations/{installation_id}/access_tokens",
                headers={
                    "Authorization": f"Bearer {app_jwt}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
            )
            if resp.status_code != 201:
                logger.error(f"Failed to obtain GitHub installation token ({resp.status_code}): {resp.text[:200]}")
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to obtain short-lived GitHub App installation token.",
                )
            token = resp.json()["token"]
            try:
                await redis_client.set(cache_key, token, ex=3000)  # 50 minutes (valid 60m)
            except Exception:
                pass
            return token


class GitHubClient:
    """
    Async GitHub REST API client supporting unauthenticated public repo access
    and authenticated GitHub App installation access, with Redis caching and rate-limit handling.
    """

    def __init__(self, installation_id: int | None = None):
        self.installation_id = installation_id

    async def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "PulseAPI-Monitor-Discovery/2.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.installation_id is not None:
            token = await GitHubAppAuth.get_installation_token(self.installation_id)
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def _request(self, method: str, path: str, cache_ttl: int = 0) -> Any:
        cache_key = f"github:api:{self.installation_id or 'pub'}:{path}"
        if cache_ttl > 0:
            try:
                cached = await redis_client.get(cache_key)
                if cached:
                    return json.loads(cached)
            except Exception:
                pass

        headers = await self._headers()
        url = f"{GITHUB_API_BASE}{path}"

        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.request(method, url, headers=headers)
        except httpx.RequestError as e:
            logger.warning(f"GitHub API network failure for {path}: {e}")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Network error while communicating with GitHub API.",
            )

        if resp.status_code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Repository, branch, or resource not found on GitHub (or private without GitHub App access).",
            )
        if resp.status_code == 403:
            remaining = resp.headers.get("X-RateLimit-Remaining")
            if remaining == "0":
                reset_ts = resp.headers.get("X-RateLimit-Reset", "")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"GitHub API rate limit exceeded. Please retry later (reset={reset_ts}) or connect via GitHub App.",
                )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden by GitHub API. Ensure repository is public or authorized via GitHub App.",
            )
        if resp.status_code == 409:
            # Empty repository
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This GitHub repository is empty (no commits yet).",
            )
        if resp.status_code >= 400:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"GitHub API returned unexpected status {resp.status_code}.",
            )

        data = resp.json()
        if cache_ttl > 0:
            try:
                await redis_client.set(cache_key, json.dumps(data), ex=cache_ttl)
            except Exception:
                pass
        return data

    async def get_repository(self, owner: str, repo: str) -> dict[str, Any]:
        data = await self._request("GET", f"/repos/{owner}/{repo}", cache_ttl=120)
        size_kb = data.get("size", 0)
        if size_kb > MAX_REPO_SIZE_KB:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Repository size ({size_kb} KB) exceeds maximum allowed scan size ({MAX_REPO_SIZE_KB} KB).",
            )
        return data

    async def list_branches(self, owner: str, repo: str) -> list[dict[str, Any]]:
        return await self._request("GET", f"/repos/{owner}/{repo}/branches?per_page=100", cache_ttl=60)

    async def get_branch_commit(self, owner: str, repo: str, branch: str) -> dict[str, Any]:
        return await self._request("GET", f"/repos/{owner}/{repo}/branches/{branch}", cache_ttl=30)

    async def get_tree(self, owner: str, repo: str, tree_sha: str, recursive: bool = True) -> list[dict[str, Any]]:
        suffix = "?recursive=1" if recursive else ""
        data = await self._request("GET", f"/repos/{owner}/{repo}/git/trees/{tree_sha}{suffix}", cache_ttl=180)
        tree = data.get("tree", [])
        safe_blobs = [
            item for item in tree
            if item.get("type") == "blob"
            and is_safe_repo_path(item.get("path", ""))
            and item.get("size", 0) <= MAX_FILE_BYTES
        ]
        return safe_blobs[:MAX_TREE_FILES]

    async def get_file_content(self, owner: str, repo: str, path: str, ref: str) -> str | None:
        if not is_safe_repo_path(path):
            return None
        cache_key = f"github:file:{self.installation_id or 'pub'}:{owner}/{repo}:{ref}:{path}"
        try:
            cached = await redis_client.get(cache_key)
            if cached is not None:
                return cached
        except Exception:
            pass

        try:
            data = await self._request("GET", f"/repos/{owner}/{repo}/contents/{path}?ref={ref}", cache_ttl=0)
        except HTTPException:
            return None

        if isinstance(data, list) or data.get("size", 0) > MAX_FILE_BYTES:
            return None

        encoding = data.get("encoding")
        content_b64 = data.get("content", "")
        if encoding == "base64" and content_b64:
            try:
                decoded = base64.b64decode(content_b64).decode("utf-8", errors="replace")
                try:
                    await redis_client.set(cache_key, decoded, ex=300)
                except Exception:
                    pass
                return decoded
            except Exception:
                return None
        return None
