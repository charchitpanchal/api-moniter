import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from passlib.context import CryptContext
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError, InvalidHashError
from jose import jwt, JWTError
from app.core.config import settings

# Primary modern hasher: Argon2id
argon2_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,  # 64 MiB
    parallelism=1,
    hash_len=32,
)

# Legacy bcrypt context for backward compatibility
bcrypt_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hashes a password using Argon2id."""
    return argon2_hasher.hash(password)


def verify_and_upgrade_password(plain_password: str, hashed_password: str) -> tuple[bool, str | None]:
    """
    Verifies a plain-text password against a hash (Argon2id or legacy bcrypt).
    If valid and using a legacy hash or outdated parameters, returns (True, new_argon2_hash).
    Otherwise returns (True, None) if valid, or (False, None) if invalid.
    """
    if not hashed_password:
        return False, None

    # Check if Argon2 hash
    if hashed_password.startswith("$argon2"):
        try:
            argon2_hasher.verify(hashed_password, plain_password)
            # Check if parameters require rehash
            if argon2_hasher.check_needs_rehash(hashed_password):
                return True, argon2_hasher.hash(plain_password)
            return True, None
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False, None

    # Fallback to bcrypt / passlib for legacy accounts
    try:
        if bcrypt_context.verify(plain_password, hashed_password):
            # Migrate legacy hash to modern Argon2id transparently
            new_hash = argon2_hasher.hash(plain_password)
            return True, new_hash
    except Exception:
        pass

    return False, None


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Convenience verification check."""
    valid, _ = verify_and_upgrade_password(plain_password, hashed_password)
    return valid


def generate_secure_token(length: int = 32) -> str:
    """Generates a high-entropy URL-safe random token."""
    return secrets.token_urlsafe(length)


def hash_token(token: str) -> str:
    """Returns SHA-256 hash of a token for secure database storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta if expires_delta else timedelta(minutes=settings.jwt_access_token_expire_minutes)
    )
    jti = secrets.token_hex(16)
    to_encode.update({"exp": expire, "type": "access", "jti": jti, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        if payload.get("type") != "access":
            return None
        return payload
    except JWTError:
        return None
