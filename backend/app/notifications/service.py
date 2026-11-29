import logging
from sqlalchemy.orm import Session
from app.models.incident import Incident
from app.models.notification import Notification, NotificationType, NotificationPreference
from app.notifications.provider import get_notification_provider, send_webhook_alert

logger = logging.getLogger("notifications.service")


async def notify_if_needed(db: Session, incident: Incident) -> None:
    """
    Sends alerts across configured channels (Email, Webhooks, In-App)
    whenever an incident is opened or resolved.
    """
    try:
        api = incident.api
        user_id = getattr(api, "user_id", None)
        prefs = None
        if user_id:
            prefs = db.query(NotificationPreference).filter(NotificationPreference.user_id == user_id).first()

        provider = get_notification_provider()

        # 1. OUTAGE ALERT
        if not incident.notified:
            # Check user preference: if prefs exist and notify_on_outage is False, skip
            should_email = True if (not prefs or (prefs.email_enabled and prefs.notify_on_outage)) else False

            sent_email = False
            if should_email:
                sent_email = await provider.send_incident_alert(incident)

            # Webhooks (Slack / Discord)
            if prefs:
                if prefs.slack_webhook_url and prefs.notify_on_outage:
                    await send_webhook_alert(
                        prefs.slack_webhook_url,
                        f"🚨 Outage Alert: {api.name} is DOWN",
                        f"Target: {api.url}\nSeverity: {incident.severity.value if hasattr(incident.severity, 'value') else incident.severity}\nError: {incident.last_error}",
                        is_slack=True,
                    )
                if prefs.discord_webhook_url and prefs.notify_on_outage:
                    await send_webhook_alert(
                        prefs.discord_webhook_url,
                        f"🚨 Outage Alert: {api.name} is DOWN",
                        f"Target: {api.url}\nSeverity: {incident.severity.value if hasattr(incident.severity, 'value') else incident.severity}\nError: {incident.last_error}",
                        is_slack=False,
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

            incident.notified = True
            db.commit()
            logger.info(f"Incident #{incident.id} alert sent (email={sent_email}). Marked as notified.")

        # 2. RECOVERY NOTICE
        elif incident.status.value == "RESOLVED" and incident.notified:
            should_email = True if (not prefs or (prefs.email_enabled and prefs.notify_on_recovery)) else False

            if should_email:
                await provider.send_recovery_alert(incident)

            # Webhooks
            if prefs:
                if prefs.slack_webhook_url and prefs.notify_on_recovery:
                    await send_webhook_alert(
                        prefs.slack_webhook_url,
                        f"✅ Service Recovered: {api.name}",
                        f"Target: {api.url}\nDowntime Duration: {incident.resolution_time or 0}s",
                        is_slack=True,
                    )
                if prefs.discord_webhook_url and prefs.notify_on_recovery:
                    await send_webhook_alert(
                        prefs.discord_webhook_url,
                        f"✅ Service Recovered: {api.name}",
                        f"Target: {api.url}\nDowntime Duration: {incident.resolution_time or 0}s",
                        is_slack=False,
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

            db.commit()
            logger.info(f"Incident #{incident.id} recovery notice sent.")

    except Exception as e:
        logger.error(f"Notification processing failed for incident #{incident.id}: {e}")
