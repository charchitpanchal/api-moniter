import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.discovery import (
    ConnectedRepository,
    DeploymentEnvironment,
    GitHubInstallation,
    WebhookDelivery,
)
from app.models.notification import Notification, NotificationType
from app.services.repository_service import create_scan_record, schedule_background_scan

logger = logging.getLogger("services.webhook")

MAX_WEBHOOK_PAYLOAD_BYTES = 1_000_000  # 1 MB


def verify_github_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Verifies X-Hub-Signature-256 using constant-time HMAC comparison."""
    secret = settings.github_webhook_secret
    if not secret:
        logger.warning("GITHUB_WEBHOOK_SECRET is not configured; rejecting signed webhook verification.")
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False

    expected = "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def process_github_webhook_event(
    db: Session,
    event_type: str,
    delivery_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """
    Idempotently handles GitHub webhook events:
      - push -> schedules background rescan if branch matches connected repo
      - deployment / deployment_status -> updates confirmed deployed commit
      - installation / installation_repositories -> updates installation status
      - repository -> updates visibility/branch metadata
    """
    existing = db.query(WebhookDelivery).filter(WebhookDelivery.delivery_id == delivery_id).first()
    if existing:
        return {"status": "duplicate_ignored", "delivery_id": delivery_id}

    installation_id = (payload.get("installation") or {}).get("id")
    delivery = WebhookDelivery(
        delivery_id=delivery_id,
        event_type=event_type,
        installation_id=installation_id,
        processing_status="RECEIVED",
    )
    db.add(delivery)
    db.commit()

    try:
        if event_type == "push":
            ref = payload.get("ref", "")
            branch = ref.removeprefix("refs/heads/")
            repo_payload = payload.get("repository") or {}
            full_name = repo_payload.get("full_name")
            head_sha = payload.get("after")

            repos = (
                db.query(ConnectedRepository)
                .filter(
                    ConnectedRepository.full_name == full_name,
                    ConnectedRepository.selected_branch == branch,
                    ConnectedRepository.sync_enabled.is_(True),
                )
                .all()
            )
            scheduled_scans = []
            for repo in repos:
                if head_sha and repo.last_scanned_commit == head_sha:
                    continue
                repo.latest_source_commit = head_sha
                scan = create_scan_record(db, repo, branch=branch, trigger_type="WEBHOOK")
                schedule_background_scan(scan.id)
                scheduled_scans.append(scan.id)

            delivery.processing_status = f"PROCESSED:{len(scheduled_scans)}_SCANS"
            delivery.processed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "accepted", "scheduled_scans": scheduled_scans}

        elif event_type in ("deployment", "deployment_status"):
            repo_payload = payload.get("repository") or {}
            full_name = repo_payload.get("full_name")
            dep = payload.get("deployment") or {}
            dep_status = (payload.get("deployment_status") or {}).get("state", "")
            sha = dep.get("sha")
            env_name = (dep.get("environment") or "production").lower()

            if full_name and sha and (event_type == "deployment" or dep_status == "success"):
                repos = db.query(ConnectedRepository).filter(ConnectedRepository.full_name == full_name).all()
                for repo in repos:
                    envs = (
                        db.query(DeploymentEnvironment)
                        .filter(DeploymentEnvironment.repository_id == repo.id, DeploymentEnvironment.name == env_name)
                        .all()
                    )
                    for env in envs:
                        env.confirmed_commit = sha
                        env.is_confirmed = True
                    db.add(
                        Notification(
                            user_id=repo.user_id,
                            title=f"Deployment Detected: {repo.full_name}",
                            message=f"Confirmed deployment on {env_name} at commit {sha[:7]}.",
                            type=NotificationType.SYSTEM,
                            link="/repositories",
                        )
                    )
            delivery.processing_status = "PROCESSED"
            delivery.processed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "accepted"}

        elif event_type == "installation":
            action = payload.get("action")
            if installation_id:
                inst = (
                    db.query(GitHubInstallation)
                    .filter(GitHubInstallation.installation_id == installation_id)
                    .first()
                )
                if inst:
                    if action in ("deleted", "suspend"):
                        inst.status = "REMOVED" if action == "deleted" else "SUSPENDED"
                        for repo in inst.repositories:
                            repo.sync_enabled = False
                            repo.sync_status = "ACCESS_REVOKED"
                            db.add(
                                Notification(
                                    user_id=repo.user_id,
                                    title=f"GitHub Access Revoked: {repo.full_name}",
                                    message="GitHub App installation was removed or suspended. Synchronization paused.",
                                    type=NotificationType.SYSTEM,
                                    link="/repositories",
                                )
                            )
                    elif action == "unsuspend":
                        inst.status = "ACTIVE"
            delivery.processing_status = "PROCESSED"
            delivery.processed_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "accepted"}

        delivery.processing_status = "IGNORED_UNSUBSCRIBED"
        delivery.processed_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "ignored", "event": event_type}

    except Exception as e:
        delivery.processing_status = "FAILED"
        delivery.error_message = str(e)[:500]
        db.commit()
        raise
