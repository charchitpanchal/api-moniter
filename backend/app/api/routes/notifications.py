from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, field_validator

from app.db.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User
from app.models.notification import Notification, NotificationPreference, NotificationType
from app.core.ssrf import validate_url_safe
from app.core.encryption import encrypt_string, decrypt_string
from app.notifications.provider import send_webhook_alert, get_notification_provider

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


class NotificationOut(BaseModel):
    id: int
    title: str
    message: str
    type: NotificationType
    is_read: bool
    link: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationPreferencesUpdate(BaseModel):
    email_enabled: Optional[bool] = None
    in_app_enabled: Optional[bool] = None
    slack_webhook_url: Optional[str] = None
    discord_webhook_url: Optional[str] = None
    notify_on_outage: Optional[bool] = None
    notify_on_recovery: Optional[bool] = None
    notify_on_anomaly: Optional[bool] = None

    @field_validator("slack_webhook_url", "discord_webhook_url")
    @classmethod
    def validate_webhook(cls, v: Optional[str]) -> Optional[str]:
        if v:
            validate_url_safe(v)
        return v


class NotificationPreferencesOut(BaseModel):
    email_enabled: bool
    in_app_enabled: bool
    slack_webhook_url: Optional[str] = None
    discord_webhook_url: Optional[str] = None
    notify_on_outage: bool
    notify_on_recovery: bool
    notify_on_anomaly: bool

    model_config = {"from_attributes": True}


class TestEmailRequest(BaseModel):
    to_email: Optional[EmailStr] = None


@router.get("", response_model=List[NotificationOut])
def list_notifications(
    unread_only: bool = False,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    return query.order_by(Notification.created_at.desc()).limit(min(limit, 100)).all()


@router.patch("/{notification_id}/read")
def mark_as_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"message": "Notification marked as read"}


@router.post("/mark-all-read")
def mark_all_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read.is_(False),
    ).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read"}


@router.get("/preferences", response_model=NotificationPreferencesOut)
def get_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()
    if not prefs:
        prefs = NotificationPreference(user_id=current_user.id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)

    return NotificationPreferencesOut(
        email_enabled=prefs.email_enabled,
        in_app_enabled=prefs.in_app_enabled,
        slack_webhook_url=decrypt_string(prefs.slack_webhook_url) if prefs.slack_webhook_url else None,
        discord_webhook_url=decrypt_string(prefs.discord_webhook_url) if prefs.discord_webhook_url else None,
        notify_on_outage=prefs.notify_on_outage,
        notify_on_recovery=prefs.notify_on_recovery,
        notify_on_anomaly=prefs.notify_on_anomaly,
    )


@router.put("/preferences", response_model=NotificationPreferencesOut)
def update_preferences(
    payload: NotificationPreferencesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()
    if not prefs:
        prefs = NotificationPreference(user_id=current_user.id)
        db.add(prefs)

    for field, val in payload.model_dump(exclude_unset=True).items():
        if field in ("slack_webhook_url", "discord_webhook_url") and val:
            val = encrypt_string(val)
        setattr(prefs, field, val)

    db.commit()
    db.refresh(prefs)

    return NotificationPreferencesOut(
        email_enabled=prefs.email_enabled,
        in_app_enabled=prefs.in_app_enabled,
        slack_webhook_url=decrypt_string(prefs.slack_webhook_url) if prefs.slack_webhook_url else None,
        discord_webhook_url=decrypt_string(prefs.discord_webhook_url) if prefs.discord_webhook_url else None,
        notify_on_outage=prefs.notify_on_outage,
        notify_on_recovery=prefs.notify_on_recovery,
        notify_on_anomaly=prefs.notify_on_anomaly,
    )


@router.post("/test-email")
async def send_test_email(
    payload: Optional[TestEmailRequest] = None,
    current_user: User = Depends(get_current_user),
):
    """Dispatches a diagnostic test email to verify SMTP handshake, credentials, and TLS."""
    target_email = str(payload.to_email if payload and payload.to_email else current_user.email).strip()
    provider = get_notification_provider()
    result = await provider.send_test_email(target_email)
    return result


@router.post("/test")
async def send_test_notification(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == current_user.id).first()

    # Create in-app notification
    notif = Notification(
        user_id=current_user.id,
        title="Test Alert",
        message="This is a test notification confirming your alert channels are active.",
        type=NotificationType.SYSTEM,
        is_read=False,
    )
    db.add(notif)
    db.commit()

    results = {"in_app": True, "email": False, "slack": False, "discord": False}

    # Test Email if enabled or fallback
    if prefs and prefs.email_enabled:
        provider = get_notification_provider()
        email_res = await provider.send_test_email(current_user.email)
        results["email"] = email_res.get("status") == "ACCEPTED"

    if prefs and prefs.slack_webhook_url:
        slack_url = decrypt_string(prefs.slack_webhook_url)
        results["slack"] = await send_webhook_alert(
            slack_url,
            "API Monitor Test",
            "This is a test notification confirming your Slack integration is working properly.",
            is_slack=True,
        )

    if prefs and prefs.discord_webhook_url:
        discord_url = decrypt_string(prefs.discord_webhook_url)
        results["discord"] = await send_webhook_alert(
            discord_url,
            "API Monitor Test",
            "This is a test notification confirming your Discord integration is working properly.",
            is_slack=False,
        )

    return {"message": "Test notifications processed", "delivery": results}
