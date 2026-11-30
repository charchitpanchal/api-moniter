import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.incident import Incident
from app.models.notification import (
    Notification,
    NotificationType,
    NotificationPreference,
    NotificationDeliveryLog,
)
from app.notifications.provider import get_notification_provider, send_webhook_alert
from app.core.encryption import decrypt_string
from app.core.config import settings

logger = logging.getLogger("notifications.service")


async def notify_if_needed(db: Session, incident: Incident) -> None:
    """
    Sends alerts across configured channels (Email, Webhooks, In-App)
    whenever an incident is opened or resolved, recording immutable delivery history logs.
    """
    try:
        api = incident.api
        user_id = getattr(api, "user_id", None)
        prefs = None
        if user_id:
            prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == user_id).first()

        provider = get_notification_provider()
        recipient_email = getattr(api.owner, "email", None) or settings.notify_email_to or settings.smtp_user

        # 1. OUTAGE ALERT
        if not incident.notified:
            should_email = True if (not prefs or (prefs.email_enabled and prefs.notify_on_outage)) else False

            sent_email = False
            if should_email and recipient_email:
                sent_email = await provider.send_incident_alert(incident)
                db.add(
                    NotificationDeliveryLog(
                        channel="EMAIL",
                        recipient=recipient_email,
                        subject=f"[CRITICAL OUTAGE] {api.name} is DOWN",
                        status="DELIVERED" if sent_email else "FAILED",
                        attempt_count=1,
                        error_message=None if sent_email else "SMTP dispatch failed",
                    )
                )

            # Webhooks (Slack / Discord)
            if prefs:
                if prefs.slack_webhook_url and prefs.notify_on_outage:
                    slack_url = decrypt_string(prefs.slack_webhook_url)
                    slack_ok = await send_webhook_alert(
                        slack_url,
                        f"🚨 Outage Alert: {api.name} is DOWN",
                        f"Target: {api.url}\nSeverity: {incident.severity.value if hasattr(incident.severity, 'value') else incident.severity}\nError: {incident.last_error}",
                        is_slack=True,
                    )
                    db.add(
                        NotificationDeliveryLog(
                            channel="SLACK",
                            recipient=slack_url[:40] + "...",
                            subject="Outage Alert",
                            status="DELIVERED" if slack_ok else "FAILED",
                            attempt_count=1,
                            error_message=None if slack_ok else "Slack webhook returned non-200 code",
                        )
                    )

                if prefs.discord_webhook_url and prefs.notify_on_outage:
                    discord_url = decrypt_string(prefs.discord_webhook_url)
                    discord_ok = await send_webhook_alert(
                        discord_url,
                        f"🚨 Outage Alert: {api.name} is DOWN",
                        f"Target: {api.url}\nSeverity: {incident.severity.value if hasattr(incident.severity, 'value') else incident.severity}\nError: {incident.last_error}",
                        is_slack=False,
                    )
                    db.add(
                        NotificationDeliveryLog(
                            channel="DISCORD",
                            recipient=discord_url[:40] + "...",
                            subject="Outage Alert",
                            status="DELIVERED" if discord_ok else "FAILED",
                            attempt_count=1,
                            error_message=None if discord_ok else "Discord webhook returned non-200 code",
                        )
                    )

            # In-App Notification
            if user_id:
                in_app = Notification(
                    user_id=user_id,
                    title=f"Outage Alert: {api.name} is DOWN",
                    message=f"Consecutive failures: {incident.failure_count}. Last error: {incident.last_error or 'Check failed'}",
                    type=NotificationType.INCIDENT,
                    is_read=False,
                    link=f"/apis/{api.id}",
                )
                db.add(in_app)
                db.add(
                    NotificationDeliveryLog(
                        channel="IN_APP",
                        recipient=f"user:{user_id}",
                        subject="Outage Alert",
                        status="DELIVERED",
                        attempt_count=1,
                    )
                )

            incident.notified = True
            db.commit()
            logger.info(f"Incident #{incident.id} alert sent (email={sent_email}). Marked as notified.")

        # 2. RECOVERY NOTICE
        elif incident.status.value == "RESOLVED" and incident.notified:
            should_email = True if (not prefs or (prefs.email_enabled and prefs.notify_on_recovery)) else False

            sent_email = False
            if should_email and recipient_email:
                sent_email = await provider.send_recovery_alert(incident)
                db.add(
                    NotificationDeliveryLog(
                        channel="EMAIL",
                        recipient=recipient_email,
                        subject=f"[RESOLVED] {api.name} has RECOVERED",
                        status="DELIVERED" if sent_email else "FAILED",
                        attempt_count=1,
                        error_message=None if sent_email else "SMTP recovery email failed",
                    )
                )

            # Webhooks
            if prefs:
                if prefs.slack_webhook_url and prefs.notify_on_recovery:
                    slack_url = decrypt_string(prefs.slack_webhook_url)
                    slack_ok = await send_webhook_alert(
                        slack_url,
                        f"✅ Service Recovered: {api.name}",
                        f"Target: {api.url}\nDowntime Duration: {incident.resolution_time or 0}s",
                        is_slack=True,
                    )
                    db.add(
                        NotificationDeliveryLog(
                            channel="SLACK",
                            recipient=slack_url[:40] + "...",
                            subject="Recovery Notice",
                            status="DELIVERED" if slack_ok else "FAILED",
                            attempt_count=1,
                        )
                    )

                if prefs.discord_webhook_url and prefs.notify_on_recovery:
                    discord_url = decrypt_string(prefs.discord_webhook_url)
                    discord_ok = await send_webhook_alert(
                        discord_url,
                        f"✅ Service Recovered: {api.name}",
                        f"Target: {api.url}\nDowntime Duration: {incident.resolution_time or 0}s",
                        is_slack=False,
                    )
                    db.add(
                        NotificationDeliveryLog(
                            channel="DISCORD",
                            recipient=discord_url[:40] + "...",
                            subject="Recovery Notice",
                            status="DELIVERED" if discord_ok else "FAILED",
                            attempt_count=1,
                        )
                    )

            # In-App Notification
            if user_id:
                in_app = Notification(
                    user_id=user_id,
                    title=f"Service Recovered: {api.name}",
                    message=f"Endpoint is responding normally (200 OK). Total downtime: {incident.resolution_time or 0}s.",
                    type=NotificationType.RECOVERY,
                    is_read=False,
                    link=f"/apis/{api.id}",
                )
                db.add(in_app)
                db.add(
                    NotificationDeliveryLog(
                        channel="IN_APP",
                        recipient=f"user:{user_id}",
                        subject="Recovery Notice",
                        status="DELIVERED",
                        attempt_count=1,
                    )
                )

            db.commit()

    except Exception as e:
        logger.error(f"Error sending notifications for incident #{incident.id}: {e}")
