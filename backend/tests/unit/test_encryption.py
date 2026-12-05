from app.core.encryption import (
    encrypt_string,
    decrypt_string,
    mask_secret,
    mask_headers_for_display,
)


def test_encryption_and_decryption_cycle():
    secret = "Bearer sk_test_51Mz928472910481234"
    encrypted = encrypt_string(secret)
    assert encrypted != secret
    assert isinstance(encrypted, str)

    decrypted = decrypt_string(encrypted)
    assert decrypted == secret


def test_mask_secret():
    secret = "sk_live_1234567890abcdef"
    masked = mask_secret(secret, visible_chars=4)
    assert masked.startswith("sk_l")
    assert masked.endswith("cdef")
    assert "••••••••" in masked


def test_mask_headers_for_display():
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer super_secret_token_12345678",
        "X-Api-Key": "live_key_9876543210",
        "Accept": "text/html",
    }
    masked = mask_headers_for_display(headers)
    assert masked["Content-Type"] == "application/json"
    assert masked["Accept"] == "text/html"
    assert "super_secret" not in masked["Authorization"]
    assert "live_key" not in masked["X-Api-Key"]


def test_production_requires_explicit_valid_encryption_key(monkeypatch):
    import pytest
    from cryptography.fernet import Fernet
    from app.core.config import settings
    from app.core.encryption import validate_encryption_config

    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "encryption_key", "")
    with pytest.raises(RuntimeError, match="ENCRYPTION_KEY must be explicitly configured"):
        validate_encryption_config()

    monkeypatch.setattr(settings, "encryption_key", "not-a-valid-fernet-key")
    with pytest.raises(RuntimeError, match="Invalid ENCRYPTION_KEY"):
        validate_encryption_config()

    monkeypatch.setattr(settings, "encryption_key", Fernet.generate_key().decode("utf-8"))
    validate_encryption_config()
