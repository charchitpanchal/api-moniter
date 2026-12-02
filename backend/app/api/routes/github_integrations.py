import json
import secrets
import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_verified_user
from app.cache.client import redis_client
from app.core.config import settings
from app.db.database import get_db
from app.models.discovery import GitHubInstallation
from app.models.user import User
from app.services.github_client import GITHUB_API_BASE, GitHubAppAuth
from app.services.webhook_service import (
    MAX_WEBHOOK_PAYLOAD_BYTES,
    process_github_webhook_event,
    verify_github_signature,
)

router = APIRouter(prefix="/api/integrations/github", tags=["GitHub Integration"])


@router.get("/status")
def get_github_integration_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns whether GitHub App is configured and lists user's active installations."""
    installations = (
        db.query(GitHubInstallation)
        .filter(GitHubInstallation.user_id == current_user.id, GitHubInstallation.status == "ACTIVE")
        .all()
    )
    return {
        "github_app_configured": GitHubAppAuth.is_configured(),
        "github_app_slug": settings.github_app_slug or None,
        "installations": [
            {
                "id": i.id,
                "installation_id": i.installation_id,
                "account_login": i.account_login,
                "account_type": i.account_type,
                "status": i.status,
            }
            for i in installations
        ],
    }


@router.get("/install")
async def get_github_install_url(
    current_user: User = Depends(get_verified_user),
):
    """Generates a GitHub App installation URL with CSRF state parameter."""
    if not settings.github_app_slug:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GitHub App slug (GITHUB_APP_SLUG) is not configured. Public repository import is available without GitHub App credentials.",
        )
    state = secrets.token_urlsafe(24)
    try:
        await redis_client.set(f"github:oauth_state:{state}", str(current_user.id), ex=600)
    except Exception:
        pass
    install_url = f"https://github.com/apps/{settings.github_app_slug}/installations/new?state={state}"
    return {"install_url": install_url, "state": state}


@router.get("/callback")
async def github_install_callback(
    installation_id: int,
    setup_action: str = "install",
    state: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    """Links a verified GitHub App installation to the authenticated user."""
    if state:
        try:
            stored_uid = await redis_client.get(f"github:oauth_state:{state}")
            if stored_uid and int(stored_uid) != current_user.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid OAuth state.")
            await redis_client.delete(f"github:oauth_state:{state}")
        except HTTPException:
            raise
        except Exception:
            pass

    app_jwt = GitHubAppAuth.create_app_jwt()
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{GITHUB_API_BASE}/app/installations/{installation_id}",
            headers={
                "Authorization": f"Bearer {app_jwt}",
                "Accept": "application/vnd.github+json",
            },
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid GitHub installation ID.")
        inst_data = resp.json()

    account = inst_data.get("account") or {}
    existing = (
        db.query(GitHubInstallation)
        .filter(GitHubInstallation.installation_id == installation_id)
        .first()
    )
    if existing:
        if existing.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Installation is already claimed by another user.")
        existing.status = "ACTIVE"
        existing.account_login = account.get("login", existing.account_login)
    else:
        existing = GitHubInstallation(
            user_id=current_user.id,
            installation_id=installation_id,
            account_login=account.get("login", "unknown"),
            account_type=account.get("type", "User"),
            status="ACTIVE",
        )
        db.add(existing)
    db.commit()
    db.refresh(existing)
    return {"status": "connected", "installation_id": existing.installation_id, "account": existing.account_login}


@router.get("/repositories")
async def list_installation_repositories(
    installation_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists repositories accessible to the user's GitHub App installation."""
    query = db.query(GitHubInstallation).filter(
        GitHubInstallation.user_id == current_user.id,
        GitHubInstallation.status == "ACTIVE",
    )
    if installation_id:
        query = query.filter(GitHubInstallation.installation_id == installation_id)
    inst = query.first()
    if not inst:
        return {"repositories": []}

    token = await GitHubAppAuth.get_installation_token(inst.installation_id)
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{GITHUB_API_BASE}/installation/repositories?per_page=100",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            },
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to fetch installation repositories.")
        repos = resp.json().get("repositories", [])
        return {
            "installation_id": inst.installation_id,
            "repositories": [
                {
                    "github_repo_id": r["id"],
                    "owner": r["owner"]["login"],
                    "name": r["name"],
                    "full_name": r["full_name"],
                    "private": r["private"],
                    "default_branch": r.get("default_branch", "main"),
                    "language": r.get("language"),
                }
                for r in repos
            ],
        }


@router.post("/webhook")
async def github_webhook_receiver(
    request: Request,
    x_github_event: str = Header(..., alias="X-GitHub-Event"),
    x_github_delivery: str = Header(..., alias="X-GitHub-Delivery"),
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
    db: Session = Depends(get_db),
):
    """
    Receives signed GitHub webhook events (push, deployment, deployment_status, installation).
    Validates raw body HMAC-SHA256 signature and deduplicates by X-GitHub-Delivery.
    """
    raw_body = await request.body()
    if len(raw_body) > MAX_WEBHOOK_PAYLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Webhook payload too large.")

    if not verify_github_signature(raw_body, x_hub_signature_256):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid GitHub webhook signature.")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Malformed JSON webhook payload.")

    return process_github_webhook_event(db, x_github_event, x_github_delivery, payload)


@router.delete("/disconnect")
def disconnect_github_installation(
    installation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_verified_user),
):
    inst = (
        db.query(GitHubInstallation)
        .filter(
            GitHubInstallation.installation_id == installation_id,
            GitHubInstallation.user_id == current_user.id,
        )
        .first()
    )
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="GitHub installation not found.")
    inst.status = "REMOVED"
    for repo in inst.repositories:
        repo.sync_enabled = False
        repo.sync_status = "DISCONNECTED"
    db.commit()
    return {"status": "disconnected", "installation_id": installation_id}
