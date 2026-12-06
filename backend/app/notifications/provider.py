import asyncio
import logging
import smtplib
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import httpx

from app.models.incident import Incident
from app.core.config import settings
from app.core.ssrf import validate_url_safe
from app.notifications.templates import (
    render_incident_alert_email,
    render_recovery_email,
    render_test_email,
)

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

    @abstractmethod
    async def send_test_email(self, to_email: str) -> dict:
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

    async def send_test_email(self, to_email: str) -> dict:
        logger.info(f"[CONSOLE NOTIFIER] Test email logged to destination: {to_email}")
        return {
            "status": "ACCEPTED",
            "provider": "console",
            "recipient": to_email,
            "message": "Console notifier simulated email delivery successfully.",
        }


class EmailNotifier(NotificationProvider):
    def _send_email_blocking(
        self, to_email: str, subject: str, text_content: str, html_content: str | None = None
    ) -> tuple[bool, str]:
        if not settings.smtp_user or not settings.smtp_host:
            msg = "SMTP credentials (smtp_user/smtp_host) are not configured."
            logger.warning(msg)
            return False, msg

        sender = settings.smtp_from or settings.smtp_user

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = sender
            msg["To"] = to_email

            part1 = MIMEText(text_content, "plain")
            msg.attach(part1)

            if html_content:
                part2 = MIMEText(html_content, "html")
                msg.attach(part2)

            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=12) as server:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(sender, to_email, msg.as_string())
            return True, "Email delivered successfully."
        except smtplib.SMTPAuthenticationError as e:
            err = f"SMTP Authentication failed: {e.smtp_code} {e.smtp_error.decode('utf-8', errors='ignore') if isinstance(e.smtp_error, bytes) else str(e)}"
            logger.error(err)
            return False, err
        except Exception as e:
            err = f"SMTP Delivery error: {str(e)}"
            logger.error(f"Email send failed to {to_email}: {e}")
            return False, err

    async def _send_via_resend(
        self, to_email: str, subject: str, text_content: str, html_content: str | None = None
    ) -> tuple[bool, str]:
        sender = settings.resend_from or "API Monitor <onboarding@resend.dev>"
        payload: dict = {
            "from": sender,
            "to": [to_email],
            "subject": subject,
            "text": text_content,
        }
        if html_content:
            payload["html"] = html_content
        try:
            async with httpx.AsyncClient(timeout=12) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={
                        "Authorization": f"Bearer {settings.resend_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            if resp.status_code in (200, 201):
                return True, "Email delivered via Resend HTTPS API."
            err = f"Resend API error ({resp.status_code}): {resp.text[:300]}"
            logger.error(err)
            return False, err
        except Exception as e:
            err = f"Resend HTTPS delivery error: {str(e)}"
            logger.error(f"Resend email send failed to {to_email}: {e}")
            return False, err

    async def _send_via_brevo(
        self, to_email: str, subject: str, text_content: str, html_content: str | None = None
    ) -> tuple[bool, str]:
        sender_email = settings.brevo_from_email or settings.smtp_from or settings.smtp_user
        if not sender_email:
            msg = "BREVO_FROM_EMAIL (or SMTP_FROM/SMTP_USER) must be set to a verified Brevo sender email."
            logger.warning(msg)
            return False, msg

        payload: dict = {
            "sender": {
                "name": settings.brevo_from_name or settings.app_name,
                "email": sender_email,
            },
            "to": [{"email": to_email}],
            "subject": subject,
            "textContent": text_content,
        }
        if html_content:
            payload["htmlContent"] = html_content

        try:
            async with httpx.AsyncClient(timeout=12) as client:
                resp = await client.post(
                    "https://api.brevo.com/v3/smtp/email",
                    headers={
                        "api-key": settings.brevo_api_key,
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    json=payload,
                )
            if resp.status_code in (200, 201, 202):
                return True, "Email delivered via Brevo HTTPS API."
            err = f"Brevo API error ({resp.status_code}): {resp.text[:300]}"
            logger.error(err)
            return False, err
        except Exception as e:
            err = f"Brevo HTTPS delivery error: {str(e)}"
            logger.error(f"Brevo email send failed to {to_email}: {e}")
            return False, err

    async def _send_email_async(
        self, to_email: str, subject: str, text_content: str, html_content: str | None = None
    ) -> tuple[bool, str]:
        if settings.brevo_api_key:
            return await self._send_via_brevo(to_email, subject, text_content, html_content)
        if settings.resend_api_key:
            return await self._send_via_resend(to_email, subject, text_content, html_content)
        return await asyncio.to_thread(
            self._send_email_blocking, to_email, subject, text_content, html_content
        )

    async def send_incident_alert(self, incident: Incident) -> bool:
        api = incident.api
        recipient = getattr(api.owner, "email", None) or settings.notify_email_to or settings.smtp_user
        if not recipient:
            logger.warning("No recipient found for incident alert.")
            return False

        subject = f"[CRITICAL OUTAGE] {api.name} is DOWN"
        text, html = render_incident_alert_email(
            api_name=api.name,
            api_url=api.url,
            severity=incident.severity,
            failure_count=incident.failure_count,
            last_error=incident.last_error,
            started_at=str(incident.started_at or datetime.now(timezone.utc)),
            dashboard_url=f"{settings.app_base_url}/dashboard",
        )
        success, _ = await self._send_email_async(recipient, subject, text, html)
        return success

    async def send_recovery_alert(self, incident: Incident) -> bool:
        api = incident.api
        recipient = getattr(api.owner, "email", None) or settings.notify_email_to or settings.smtp_user
        if not recipient:
            return False

        subject = f"[RESOLVED] {api.name} has RECOVERED"
        text, html = render_recovery_email(
            api_name=api.name,
            api_url=api.url,
            downtime_seconds=incident.resolution_time or 0,
            resolved_at=str(incident.resolved_at or datetime.now(timezone.utc)),
            dashboard_url=f"{settings.app_base_url}/dashboard",
        )
        success, _ = await self._send_email_async(recipient, subject, text, html)
        return success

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
        success, _ = await self._send_email_async(to_email, subject, text, html)
        return success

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
        success, _ = await self._send_email_async(to_email, subject, text, html)
        return success

    async def send_test_email(self, to_email: str) -> dict:
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        subject = f"[TEST] API Monitor SMTP Verification - {now_str}"
        text, html = render_test_email(
            app_name=settings.app_name,
            sent_at=now_str,
            to_email=to_email,
        )
        success, message = await self._send_email_async(to_email, subject, text, html)
        return {
            "status": "ACCEPTED" if success else "FAILED",
            "provider": "email",
            "recipient": to_email,
            "message": message,
        }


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
    if provider_name == "email":
        return EmailNotifier()
    return ConsoleNotifier()
