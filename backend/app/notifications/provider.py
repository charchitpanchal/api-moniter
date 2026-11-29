import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from abc import ABC, abstractmethod
import httpx
from app.models.incident import Incident
from app.core.config import settings
from app.core.ssrf import validate_url_safe

logger = logging.getLogger("notifications.provider")


class NotificationProvider(ABC):
    @abstractmethod
    async def send_incident_alert(self, incident: Incident) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def send_recovery_alert(self, incident: Incident) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def send_verification_email(self, to_email: str, name: str, verify_url: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def send_password_reset_email(self, to_email: str, name: str, reset_url: str) -> bool:
        raise NotImplementedError


class ConsoleNotifier(NotificationProvider):
    async def send_incident_alert(self, incident: Incident) -> bool:
        api = incident.api
        logger.warning(
            f" [ALERT] INCIDENT DETECTED - API: {api.name} ({api.url}) "
            f"| Severity: {incident.severity} "
            f"| Failures: {incident.failure_count} "
            f"| Last Error: {incident.last_error}"
        )
        return True

    async def send_recovery_alert(self, incident: Incident) -> bool:
        api = incident.api
        logger.info(
            f" [RECOVERY] API RECOVERED - API: {api.name} "
            f"| Downtime Duration: {incident.resolution_time}s"
        )
        return True

    async def send_verification_email(self, to_email: str, name: str, verify_url: str) -> bool:
        logger.info(
            f"\n==================== [VERIFY EMAIL] ====================\n"
            f"To: {to_email} (User: {name})\n"
            f"Verification Link: {verify_url}\n"
            f"========================================================\n"
        )
        return True

    async def send_password_reset_email(self, to_email: str, name: str, reset_url: str) -> bool:
        logger.info(
            f"\n==================== [PASSWORD RESET] ====================\n"
            f"To: {to_email} (User: {name})\n"
            f"Reset Link: {reset_url}\n"
            f"==========================================================\n"
        )
        return True


class EmailNotifier(NotificationProvider):
    def _send_email_sync(self, to_email: str, subject: str, text_content: str, html_content: str | None = None) -> bool:
        if not settings.smtp_user or not settings.smtp_host:
            logger.warning("SMTP is not configured. Falling back to console logging.")
            print(f"[Email Notification to {to_email}] Subject: {subject}\n{text_content}")
            return True

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = settings.smtp_user
            msg["To"] = to_email

            part1 = MIMEText(text_content, "plain")
            msg.attach(part1)

            if html_content:
                part2 = MIMEText(html_content, "html")
                msg.attach(part2)

            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(settings.smtp_user, to_email, msg.as_string())
            return True
        except Exception as e:
            logger.error(f"Email send failed to {to_email}: {e}")
            return False

    async def send_incident_alert(self, incident: Incident) -> bool:
        api = incident.api
        recipient = getattr(api.owner, "email", settings.notify_email_to)
        subject = f"[CRITICAL] Outage Alert: {api.name} is DOWN"
        text = (
            f"API Monitor Outage Alert\n\n"
            f"Monitor: {api.name}\n"
            f"URL: {api.url}\n"
            f"Severity: {incident.severity}\n"
            f"Consecutive Failures: {incident.failure_count}\n"
            f"Last Error: {incident.last_error}\n"
            f"Timestamp: {incident.started_at} UTC\n\n"
            f"Log in to your dashboard to review AI root-cause analysis."
        )
        html = f"""
        <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 600px; margin: auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 8px;">
            <h2 style="color: #dc2626; margin-top: 0;">Outage Detected: {api.name}</h2>
            <p>An outage was detected on your monitored endpoint.</p>
            <table style="width: 100%; border-collapse: collapse; margin: 16px 0;">
                <tr><td style="padding: 8px 0; color: #64748b;"><strong>Endpoint:</strong></td><td>{api.url}</td></tr>
                <tr><td style="padding: 8px 0; color: #64748b;"><strong>Severity:</strong></td><td><span style="background: #fee2e2; color: #991b1b; padding: 2px 8px; border-radius: 4px; font-weight: bold;">{incident.severity}</span></td></tr>
                <tr><td style="padding: 8px 0; color: #64748b;"><strong>Failures:</strong></td><td>{incident.failure_count}</td></tr>
                <tr><td style="padding: 8px 0; color: #64748b;"><strong>Error:</strong></td><td><code>{incident.last_error}</code></td></tr>
            </table>
            <p style="margin-top: 24px; font-size: 13px; color: #94a3b8;">API Monitor SaaS Platform</p>
        </div>
        """
        return self._send_email_sync(recipient, subject, text, html)

    async def send_recovery_alert(self, incident: Incident) -> bool:
        api = incident.api
        recipient = getattr(api.owner, "email", settings.notify_email_to)
        subject = f"[RESOLVED] Recovery Notice: {api.name} is Back UP"
        text = (
            f"API Monitor Recovery Notice\n\n"
            f"Monitor: {api.name}\n"
            f"Downtime Duration: {incident.resolution_time} seconds\n"
            f"Resolved At: {incident.resolved_at} UTC\n"
        )
        html = f"""
        <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 600px; margin: auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 8px;">
            <h2 style="color: #16a34a; margin-top: 0;">Service Recovered: {api.name}</h2>
            <p>Your API has responded with expected status codes and is now operating normally.</p>
            <p><strong>Total Downtime:</strong> {incident.resolution_time} seconds</p>
            <p style="margin-top: 24px; font-size: 13px; color: #94a3b8;">API Monitor SaaS Platform</p>
        </div>
        """
        return self._send_email_sync(recipient, subject, text, html)

    async def send_verification_email(self, to_email: str, name: str, verify_url: str) -> bool:
        subject = "Verify your API Monitor account email"
        text = (
            f"Hi {name},\n\n"
            f"Welcome to API Monitor! Please verify your email by clicking the link below:\n\n"
            f"{verify_url}\n\n"
            f"This link expires in 24 hours. If you did not create this account, please ignore this email."
        )
        html = f"""
        <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 600px; margin: auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 8px;">
            <h2 style="color: #4f46e5; margin-top: 0;">Welcome to API Monitor</h2>
            <p>Hi {name},</p>
            <p>Please confirm your email address to activate your full monitoring capabilities.</p>
            <div style="margin: 24px 0;">
                <a href="{verify_url}" style="background: #4f46e5; color: #ffffff; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: 600; display: inline-block;">Verify Email Address</a>
            </div>
            <p style="color: #64748b; font-size: 13px;">Or copy and paste this link in your browser:<br/><a href="{verify_url}">{verify_url}</a></p>
            <p style="color: #94a3b8; font-size: 12px;">This link will expire in 24 hours.</p>
        </div>
        """
        return self._send_email_sync(to_email, subject, text, html)

    async def send_password_reset_email(self, to_email: str, name: str, reset_url: str) -> bool:
        subject = "Reset your API Monitor password"
        text = (
            f"Hi {name},\n\n"
            f"We received a request to reset your password. Click the link below to set a new password:\n\n"
            f"{reset_url}\n\n"
            f"This link expires in 1 hour. If you did not request this change, you can safely ignore this email."
        )
        html = f"""
        <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 600px; margin: auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 8px;">
            <h2 style="color: #0f172a; margin-top: 0;">Password Reset Request</h2>
            <p>Hi {name},</p>
            <p>We received a request to reset the password for your account.</p>
            <div style="margin: 24px 0;">
                <a href="{reset_url}" style="background: #4f46e5; color: #ffffff; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: 600; display: inline-block;">Reset Password</a>
            </div>
            <p style="color: #64748b; font-size: 13px;">Or copy and paste this link in your browser:<br/><a href="{reset_url}">{reset_url}</a></p>
            <p style="color: #94a3b8; font-size: 12px;">This link expires in 1 hour. If you didn't request this, no action is needed.</p>
        </div>
        """
        return self._send_email_sync(to_email, subject, text, html)


async def send_webhook_alert(url: str, title: str, message: str, is_slack: bool = True) -> bool:
    """Sends webhook alert to Slack or Discord with SSRF verification."""
    try:
        validate_url_safe(url)
    except Exception as e:
        logger.error(f"Blocked webhook destination due to SSRF policy: {e}")
        return False

    payload = {"text": f"*{title}*\n{message}"} if is_slack else {"content": f"**{title}**\n{message}"}

    try:
        async with httpx.AsyncClient(timeout=5) as client:
            res = await client.post(url, json=payload)
            return res.status_code in (200, 204)
    except Exception as e:
        logger.warning(f"Webhook alert delivery failed: {e}")
        return False


def get_notification_provider() -> NotificationProvider:
    provider_name = (settings.notification_provider or "console").lower()
    if provider_name == "console":
        return ConsoleNotifier()
    elif provider_name == "email":
        return EmailNotifier()
    else:
        return ConsoleNotifier()
