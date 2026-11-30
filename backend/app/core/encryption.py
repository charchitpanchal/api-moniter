import base64
import hashlib
import json
import logging
from cryptography.fernet import Fernet
from app.core.config import settings

logger = logging.getLogger("core.encryption")


def _get_fernet_key() -> bytes:
    """
    Derives a 32-byte URL-safe base64-encoded key for Fernet.
    If `settings.encryption_key` is provided and valid base64 Fernet key, uses it directly.
    Otherwise, derives deterministically from `jwt_secret_key` using SHA-256.
    """
    raw_key = getattr(settings, "encryption_key", "")
    if raw_key:
        try:
            # Validate if it's already a valid Fernet key
            key_bytes = raw_key.encode("utf-8")
            if len(base64.urlsafe_b64decode(key_bytes)) == 32:
                return key_bytes
        except Exception:
            pass

    # Deterministic fallback derivation from jwt_secret_key
    seed = (getattr(settings, "jwt_secret_key", "") or "default-saas-encryption-secret").encode("utf-8")
    digest = hashlib.sha256(seed).digest()
    return base64.urlsafe_b64encode(digest)


_fernet_instance: Fernet | None = None


def get_fernet() -> Fernet:
    global _fernet_instance
    if _fernet_instance is None:
        _fernet_instance = Fernet(_get_fernet_key())
    return _fernet_instance


def encrypt_string(plaintext: str) -> str:
    """Encrypts a string into a URL-safe Fernet ciphertext token."""
    if not plaintext:
        return ""
    try:
        f = get_fernet()
        return f.encrypt(plaintext.encode("utf-8")).decode("utf-8")
    except Exception as e:
        logger.error(f"Encryption failed: {e}")
        return plaintext


def decrypt_string(ciphertext: str) -> str:
    """Decrypts a Fernet ciphertext token back into plaintext string."""
    if not ciphertext:
        return ""
    try:
        f = get_fernet()
        return f.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except Exception:
        # If decryption fails (e.g. legacy unencrypted string), return as is for backward compatibility
        return ciphertext


def mask_secret(secret: str, visible_chars: int = 4) -> str:
    """Masks API keys and secrets for safe UI rendering, e.g. 'Bearer sk_live_•••••••9a4b'."""
    if not secret:
        return ""
    if len(secret) <= visible_chars * 2:
        return "•" * len(secret)
    return secret[:visible_chars] + "••••••••" + secret[-visible_chars:]


def mask_headers_for_display(headers: dict[str, str] | None) -> dict[str, str]:
    """Returns headers with sensitive keys (Authorization, Token, Api-Key, Cookie, X-Api-Key) masked."""
    if not headers:
        return {}
    sensitive_keys = {"authorization", "x-api-key", "api-key", "token", "secret", "cookie", "proxy-authorization"}
    masked: dict[str, str] = {}
    for k, v in headers.items():
        if k.lower() in sensitive_keys:
            masked[k] = mask_secret(str(v))
        else:
            masked[k] = str(v)
    return masked
