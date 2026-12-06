from unittest.mock import AsyncMock, patch
import pytest

from app.core.config import settings
from app.monitoring import scheduler


@pytest.mark.asyncio
async def test_scheduler_fails_closed_in_production_when_redis_unavailable(monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    with (
        patch.object(scheduler.redis_client, "set", new=AsyncMock(side_effect=ConnectionError("redis down"))),
        patch("app.monitoring.scheduler.SessionLocal") as mock_session,
    ):
        await scheduler.run_due_checks()
        mock_session.assert_not_called()


def test_ready_endpoint_reports_redis_connection_failure(client, monkeypatch):
    from cryptography.fernet import Fernet
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "encryption_key", Fernet.generate_key().decode("utf-8"))

    with patch("app.main.redis_client.ping", new=AsyncMock(side_effect=ConnectionError("Connection refused"))):
        res = client.get("/ready")
        assert res.status_code == 503
        body = res.json()
        assert body["ready"] is False
        assert body["checks"]["redis"] is False
        assert "redis" in body["errors"]
        assert "ConnectionError" in body["errors"]["redis"]


def test_normalize_database_url_for_render_postgres():
    from app.db.database import normalize_database_url

    assert normalize_database_url("postgres://user:pass@host:5432/db") == "postgresql+psycopg2://user:pass@host:5432/db"
    assert normalize_database_url("postgresql://user:pass@host:5432/db") == "postgresql+psycopg2://user:pass@host:5432/db"
    assert normalize_database_url("postgresql+psycopg2://user:pass@host:5432/db") == "postgresql+psycopg2://user:pass@host:5432/db"
    assert normalize_database_url("sqlite:///./test.db") == "sqlite:///./test.db"


@pytest.mark.asyncio
async def test_email_notifier_uses_resend_https_when_configured(monkeypatch):
    from app.notifications.provider import EmailNotifier

    monkeypatch.setattr(settings, "resend_api_key", "re_test_123")
    monkeypatch.setattr(settings, "resend_from", "API Monitor <onboarding@resend.dev>")

    class FakeResp:
        status_code = 200
        text = '{"id":"email_123"}'

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=FakeResp())) as mock_post:
        notifier = EmailNotifier()
        res = await notifier.send_test_email("user@example.com")
        assert res["status"] == "ACCEPTED"
        assert "Resend" in res["message"]
        mock_post.assert_called_once()


@pytest.mark.asyncio
async def test_email_notifier_uses_brevo_https_when_configured(monkeypatch):
    from app.notifications.provider import EmailNotifier

    monkeypatch.setattr(settings, "brevo_api_key", "xkeysib-test-123")
    monkeypatch.setattr(settings, "brevo_from_email", "sender@example.com")

    class FakeResp:
        status_code = 201
        text = '{"messageId":"<msg-123>"}'

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=FakeResp())) as mock_post:
        notifier = EmailNotifier()
        res = await notifier.send_test_email("recipient@example.com")
        assert res["status"] == "ACCEPTED"
        assert "Brevo" in res["message"]
        mock_post.assert_called_once()
