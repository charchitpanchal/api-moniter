import hashlib
import hmac
import json
from unittest.mock import AsyncMock, patch

from app.core.config import settings
from app.models.discovery import ConnectedRepository, DiscoveredEndpoint, DiscoveryMethod, ConfidenceLevel, EndpointChangeType


def test_public_repo_import_scan_bulk_monitor_and_isolation(client, auth_headers):
    fake_meta = {
        "id": 998877,
        "full_name": "acme/demo-api",
        "html_url": "https://github.com/acme/demo-api",
        "private": False,
        "default_branch": "main",
        "language": "Python",
        "size": 120,
    }
    fake_branch = {"commit": {"sha": "abc123456789", "commit": {"tree": {"sha": "tree123"}}}}
    fake_tree = [
        {"path": "requirements.txt", "type": "blob", "size": 20},
        {"path": "main.py", "type": "blob", "size": 150},
    ]
    fake_files = {
        "requirements.txt": "fastapi==0.115.0\n",
        "main.py": (
            "from fastapi import FastAPI\n"
            "app = FastAPI()\n"
            "@app.get('/health')\n"
            "def health(): return {'ok': True}\n"
            "@app.post('/payments/charge')\n"
            "def charge(): return {'ok': True}\n"
            "@app.get('/users/{user_id}')\n"
            "def get_user(user_id: int): return {'id': user_id}\n"
        ),
    }

    with (
        patch("app.services.github_client.GitHubClient.get_repository", new=AsyncMock(return_value=fake_meta)),
        patch("app.services.github_client.GitHubClient.get_branch_commit", new=AsyncMock(return_value=fake_branch)),
        patch("app.services.github_client.GitHubClient.get_tree", new=AsyncMock(return_value=fake_tree)),
        patch(
            "app.services.github_client.GitHubClient.get_file_content",
            new=AsyncMock(side_effect=lambda o, r, p, ref: fake_files.get(p)),
        ),
    ):
        res = client.post(
            "/api/repositories/import",
            json={"url": "https://github.com/acme/demo-api", "auto_scan": True},
            headers=auth_headers,
        )
        assert res.status_code == 201
        repo_data = res.json()
        repo_id = repo_data["id"]

        # Verify discovered endpoints
        ep_res = client.get(f"/api/repositories/{repo_id}/endpoints", headers=auth_headers)
        assert ep_res.status_code == 200
        eps = ep_res.json()
        assert len(eps) == 3

        health_ep = next(e for e in eps if e["path"] == "/health")
        charge_ep = next(e for e in eps if e["path"] == "/payments/charge")
        user_ep = next(e for e in eps if e["path"] == "/users/{user_id}")

        assert health_ep["monitoring_eligible"] is True
        assert charge_ep["is_sensitive"] is True
        assert charge_ep["monitoring_eligible"] is False
        assert user_ep["requires_configuration"] is True

        # SSRF protection on deployment environment URL
        ssrf_env = client.post(
            f"/api/repositories/{repo_id}/environments",
            json={"name": "production", "base_url": "http://169.254.169.254/latest"},
            headers=auth_headers,
        )
        assert ssrf_env.status_code == 400

        # Valid deployment environment URL
        env_res = client.post(
            f"/api/repositories/{repo_id}/environments",
            json={"name": "production", "base_url": "https://httpbin.org"},
            headers=auth_headers,
        )
        assert env_res.status_code == 200
        env_id = env_res.json()["id"]

        # Bulk monitor creation: health succeeds, charge rejected (unsafe), user rejected (unresolved param)
        bulk_res = client.post(
            "/api/discovery/bulk-monitor",
            json={"environment_id": env_id, "endpoint_ids": [health_ep["id"], charge_ep["id"], user_ep["id"]]},
            headers=auth_headers,
        )
        assert bulk_res.status_code == 200
        bulk_data = bulk_res.json()
        assert bulk_data["created_count"] == 1
        assert bulk_data["failed_count"] == 2

        # Idempotent re-import reports already_monitored_count == 1
        bulk_res_2 = client.post(
            "/api/discovery/bulk-monitor",
            json={"environment_id": env_id, "endpoint_ids": [health_ep["id"]]},
            headers=auth_headers,
        )
        assert bulk_res_2.status_code == 200
        assert bulk_res_2.json()["created_count"] == 0
        assert bulk_res_2.json()["already_monitored_count"] == 1


def test_webhook_signature_validation_and_deduplication(client, monkeypatch):
    monkeypatch.setattr(settings, "github_webhook_secret", "test_webhook_secret_123")

    payload = {
        "ref": "refs/heads/main",
        "after": "deadbeef1234",
        "repository": {"full_name": "acme/nonexistent"},
    }
    raw = json.dumps(payload).encode("utf-8")
    sig = "sha256=" + hmac.new(b"test_webhook_secret_123", raw, hashlib.sha256).hexdigest()

    # Invalid signature rejected
    bad_res = client.post(
        "/api/integrations/github/webhook",
        content=raw,
        headers={
            "X-GitHub-Event": "push",
            "X-GitHub-Delivery": "deliv-1",
            "X-Hub-Signature-256": "sha256=invalid",
            "Content-Type": "application/json",
        },
    )
    assert bad_res.status_code == 401

    # Valid signature accepted
    ok_res = client.post(
        "/api/integrations/github/webhook",
        content=raw,
        headers={
            "X-GitHub-Event": "push",
            "X-GitHub-Delivery": "deliv-1",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "accepted"

    # Duplicate delivery ID ignored idempotently
    dup_res = client.post(
        "/api/integrations/github/webhook",
        content=raw,
        headers={
            "X-GitHub-Event": "push",
            "X-GitHub-Delivery": "deliv-1",
            "X-Hub-Signature-256": sig,
            "Content-Type": "application/json",
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["status"] == "duplicate_ignored"
