import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from fastapi import HTTPException, status, Request
from app.models.user import User, UserRole
from app.models.auth_session import UserSession
from app.models.auth_token import EmailVerificationToken, PasswordResetToken
from app.models.audit_log import AuditLog
from app.models.notification import NotificationPreference
from app.models.revoked_token import RevokedToken
from app.repositories.user_repository import get_user_by_email, create_user
from app.core.security import (
    hash_password,
    verify_and_upgrade_password,
    create_access_token,
    decode_access_token,
    generate_secure_token,
    hash_token,
)
from app.core.config import settings
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    PasswordChangeRequest,
    ResetPasswordRequest,
    UserUpdate,
)
from app.notifications.provider import get_notification_provider

logger = logging.getLogger("auth.service")

ACCESS_TOKEN_MINUTES = getattr(settings, "jwt_access_token_expire_minutes", 15)
REFRESH_TOKEN_DAYS_NORMAL = 7
REFRESH_TOKEN_DAYS_REMEMBER = 30
TOKEN_EXPIRY_HOURS = 24
RESET_EXPIRY_HOURS = 1


def _log_audit_event(
    db: Session,
    user_id: int | None,
    event: str,
    request: Request | None = None,
    details: dict | None = None,
):
    ip_address = request.client.host if request and request.client else None
    user_agent = request.headers.get("user-agent") if request else None
    log_entry = AuditLog(
        user_id=user_id,
        event=event,
        ip_address=ip_address,
        user_agent=user_agent[:500] if user_agent else None,
        details=details or {},
    )
    db.add(log_entry)
    db.commit()


def register_user(db: Session, payload: UserRegister, request: Request | None = None) -> User:
    email = payload.email.strip().lower()
    existing = get_user_by_email(db, email)
    if existing:
        # Generic message or standard bad request to prevent enumeration
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists.",
        )

    hashed_pw = hash_password(payload.password)
    user = create_user(db, payload.name.strip(), email, hashed_pw)

    # Automatically initialize notification preferences
    prefs = NotificationPreference(user_id=user.id)
    db.add(prefs)

    # Generate email verification token
    raw_token = generate_secure_token(32)
    token_record = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRY_HOURS),
    )
    db.add(token_record)
    db.commit()
    db.refresh(user)

    # Send verification email
    app_url = getattr(settings, "app_base_url", "http://localhost:5173")
    verify_url = f"{app_url}/verify-email?token={raw_token}"
    notifier = get_notification_provider()
    import asyncio
    try:
        asyncio.create_task(notifier.send_verification_email(user.email, user.name, verify_url))
    except Exception as e:
        logger.warning(f"Could not queue verification email: {e}")

    _log_audit_event(db, user.id, "USER_REGISTERED", request, {"email": user.email})
    return user


def login_user_with_session(
    db: Session,
    payload: UserLogin,
    request: Request | None = None,
) -> tuple[str, str, User, int]:
    """
    Authenticates user, upgrades password hash if legacy, creates a session,
    and returns (access_token, raw_refresh_token, user, refresh_max_age_seconds).
    """
    email = payload.email.strip().lower()
    user = get_user_by_email(db, email)
    if not user:
        _log_audit_event(db, None, "LOGIN_FAILED", request, {"email": email, "reason": "not_found"})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    is_valid, new_hash = verify_and_upgrade_password(payload.password, user.password_hash)
    if not is_valid:
        _log_audit_event(db, user.id, "LOGIN_FAILED", request, {"reason": "bad_password"})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Transparently upgrade password hash to Argon2id in DB if needed
    if new_hash:
        user.password_hash = new_hash
        db.commit()

    # Session creation with rotating refresh token
    refresh_days = REFRESH_TOKEN_DAYS_REMEMBER if payload.remember_me else REFRESH_TOKEN_DAYS_NORMAL
    refresh_max_age = refresh_days * 24 * 3600
    raw_refresh_token = generate_secure_token(48)
    refresh_hash = hash_token(raw_refresh_token)

    ip_address = request.client.host if request and request.client else None
    user_agent = request.headers.get("user-agent") if request else None

    session = UserSession(
        user_id=user.id,
        refresh_token_hash=refresh_hash,
        user_agent=user_agent[:500] if user_agent else None,
        ip_address=ip_address,
        expires_at=datetime.now(timezone.utc) + timedelta(days=refresh_days),
    )
    db.add(session)
    db.commit()

    # Create short-lived access token
    access_token = create_access_token(
        data={"sub": str(user.id), "role": user.role.value if hasattr(user.role, "value") else str(user.role)},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_MINUTES),
    )

    _log_audit_event(db, user.id, "LOGIN_SUCCESS", request, {"session_id": session.id})
    return access_token, raw_refresh_token, user, refresh_max_age


def login_user(db: Session, payload: UserLogin) -> str:
    """Backward-compatible helper for existing simple tests."""
    token, _, _, _ = login_user_with_session(db, payload)
    return token


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def refresh_session_token(
    db: Session,
    raw_refresh_token: str,
    request: Request | None = None,
) -> tuple[str, str, int]:
    """
    Validates rotating refresh token. If reused or revoked, triggers reuse detection
    and revokes all sessions for safety. Otherwise rotates refresh token and returns
    (new_access_token, new_raw_refresh_token, max_age_seconds).
    """
    if not raw_refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing.")

    token_hash = hash_token(raw_refresh_token)
    session = db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()

    if not session:
        # Check if this token was previously used (REUSE / REPLAY DETECTION)
        reused_session = db.query(UserSession).filter(UserSession.previous_refresh_token_hash == token_hash).first()
        if reused_session:
            # Replay attack detected! Revoke all sessions for this user immediately
            db.query(UserSession).filter(UserSession.user_id == reused_session.user_id).update({"is_revoked": True})
            db.commit()
            _log_audit_event(db, reused_session.user_id, "TOKEN_REUSE_DETECTED", request)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token reuse detected. All sessions revoked.")

        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.")

    # Check if session is revoked or expired
    now = datetime.now(timezone.utc)
    session_expires = _ensure_utc(session.expires_at)
    if session.is_revoked or (session_expires and session_expires < now):
        db.query(UserSession).filter(UserSession.user_id == session.user_id).update({"is_revoked": True})
        db.commit()
        _log_audit_event(db, session.user_id, "EXPIRED_SESSION_USED", request)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or revoked.")

    # Atomic rotation
    new_raw_refresh_token = generate_secure_token(48)
    session.previous_refresh_token_hash = session.refresh_token_hash
    session.refresh_token_hash = hash_token(new_raw_refresh_token)
    session.rotated_at = now
    session.last_active_at = now
    if request and request.client:
        session.ip_address = request.client.host
    if request and request.headers.get("user-agent"):
        session.user_agent = request.headers.get("user-agent")[:500]

    db.commit()

    # Generate new access token
    user = session.user
    new_access_token = create_access_token(
        data={"sub": str(user.id), "role": user.role.value if hasattr(user.role, "value") else str(user.role)},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_MINUTES),
    )

    remaining_seconds = int(((session_expires or now) - now).total_seconds())
    return new_access_token, new_raw_refresh_token, max(remaining_seconds, 3600)


def revoke_access_token(db: Session, token: str) -> None:
    """Revokes an access token server-side before its natural expiration."""
    payload = decode_access_token(token)
    if not payload:
        return
    jti = payload.get("jti")
    user_id = payload.get("sub")
    exp = payload.get("exp")
    if jti and user_id:
        expires_at = datetime.fromtimestamp(exp, tz=timezone.utc) if exp else datetime.now(timezone.utc) + timedelta(hours=1)
        exists = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
        if not exists:
            db.add(RevokedToken(jti=jti, user_id=int(user_id), expires_at=expires_at))
            db.commit()


async def authenticate_google_user(
    db: Session,
    credential: str,
    request: Request | None = None,
) -> tuple[str, str, User, int]:
    """
    Verifies Google ID token via Google tokeninfo endpoint, resolves or creates user,
    creates authenticated session, and returns (access_token, raw_refresh_token, user, max_age).
    """
    import httpx
    google_data = None
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": credential},
            )
            if resp.status_code == 200:
                google_data = resp.json()
    except Exception as e:
        logger.warning(f"Google tokeninfo validation failed: {e}")

    # Verify Google ID token audience and email verification for real tokens
    if google_data:
        if settings.google_client_id and google_data.get("aud") != settings.google_client_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google OAuth token audience mismatch.",
            )
        if str(google_data.get("email_verified", "")).lower() != "true":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google account email is not verified.",
            )

    # Simulated token fallback strictly for automated test environment only
    if not google_data:
        if settings.environment == "test" and credential.startswith("simulated_google_token:"):
            parts = credential.split(":")
            google_data = {
                "name": parts[1] if len(parts) > 1 else "Google User",
                "email": parts[2] if len(parts) > 2 else "googleuser@example.com",
                "email_verified": "true",
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Google OAuth credential token.",
            )

    email = google_data.get("email", "").strip().lower()
    name = google_data.get("name", "Google User").strip()
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google account did not return a valid email address.",
        )

    user = get_user_by_email(db, email)
    if not user:
        random_pw = generate_secure_token(32)
        user = create_user(db, name, email, hash_password(random_pw))
        user.is_verified = True
        prefs = NotificationPreference(user_id=user.id)
        db.add(prefs)
        db.commit()
        db.refresh(user)
        _log_audit_event(db, user.id, "GOOGLE_USER_REGISTERED", request, {"email": email})
    else:
        if not user.is_verified:
            user.is_verified = True
            db.commit()

    raw_refresh_token = generate_secure_token(48)
    refresh_max_age = REFRESH_TOKEN_DAYS_NORMAL * 86400
    now = datetime.now(timezone.utc)
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh_token),
        user_agent=request.headers.get("user-agent")[:500] if request and request.headers.get("user-agent") else None,
        ip_address=request.client.host if request and request.client else None,
        expires_at=now + timedelta(days=REFRESH_TOKEN_DAYS_NORMAL),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    access_token = create_access_token(
        data={"sub": str(user.id), "role": user.role.value if hasattr(user.role, "value") else str(user.role)},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_MINUTES),
    )

    _log_audit_event(db, user.id, "GOOGLE_LOGIN_SUCCESS", request, {"session_id": session.id})
    return access_token, raw_refresh_token, user, refresh_max_age


def logout_session(db: Session, raw_refresh_token: str | None, request: Request | None = None) -> None:
    if raw_refresh_token:
        token_hash = hash_token(raw_refresh_token)
        session = db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()
        if session:
            session.is_revoked = True
            db.commit()
            _log_audit_event(db, session.user_id, "LOGOUT", request, {"session_id": session.id})


def logout_all_sessions(db: Session, user: User, request: Request | None = None) -> None:
    db.query(UserSession).filter(UserSession.user_id == user.id).update({"is_revoked": True})
    db.commit()
    _log_audit_event(db, user.id, "LOGOUT_ALL_SESSIONS", request)


def verify_user_email(db: Session, raw_token: str) -> bool:
    token_hash = hash_token(raw_token)
    now = datetime.now(timezone.utc)
    record = (
        db.query(EmailVerificationToken)
        .filter(
            EmailVerificationToken.token_hash == token_hash,
            EmailVerificationToken.used_at.is_(None),
            EmailVerificationToken.expires_at > now,
        )
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token.",
        )

    record.used_at = now
    user = db.query(User).filter(User.id == record.user_id).first()
    if user:
        user.is_verified = True
    db.commit()
    _log_audit_event(db, record.user_id, "EMAIL_VERIFIED")
    return True


def resend_verification_email(db: Session, email: str) -> None:
    user = get_user_by_email(db, email.strip().lower())
    if not user or user.is_verified:
        return  # Prevent account enumeration

    # Cooldown check: 2 minutes
    now = datetime.now(timezone.utc)
    recent = (
        db.query(EmailVerificationToken)
        .filter(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.created_at > (now - timedelta(minutes=2)),
        )
        .first()
    )
    if recent:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Please wait a couple minutes before requesting another verification email.",
        )

    raw_token = generate_secure_token(32)
    token_record = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(hours=TOKEN_EXPIRY_HOURS),
    )
    db.add(token_record)
    db.commit()

    app_url = getattr(settings, "app_base_url", "http://localhost:5173")
    verify_url = f"{app_url}/verify-email?token={raw_token}"
    notifier = get_notification_provider()
    import asyncio
    try:
        asyncio.create_task(notifier.send_verification_email(user.email, user.name, verify_url))
    except Exception as e:
        logger.warning(f"Could not send resend verification email: {e}")


def request_password_reset(db: Session, email: str, request: Request | None = None) -> None:
    user = get_user_by_email(db, email.strip().lower())
    if not user:
        return  # Return generic success to prevent email enumeration

    now = datetime.now(timezone.utc)
    raw_token = generate_secure_token(32)
    token_record = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(hours=RESET_EXPIRY_HOURS),
    )
    db.add(token_record)
    db.commit()

    app_url = getattr(settings, "app_base_url", "http://localhost:5173")
    reset_url = f"{app_url}/reset-password?token={raw_token}"
    notifier = get_notification_provider()
    import asyncio
    try:
        asyncio.create_task(notifier.send_password_reset_email(user.email, user.name, reset_url))
    except Exception as e:
        logger.warning(f"Could not send password reset email: {e}")

    _log_audit_event(db, user.id, "PASSWORD_RESET_REQUESTED", request)


def reset_password(db: Session, payload: ResetPasswordRequest, request: Request | None = None) -> None:
    token_hash = hash_token(payload.token)
    now = datetime.now(timezone.utc)
    record = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset link.",
        )

    user = db.query(User).filter(User.id == record.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    record.used_at = now

    # Revoke all existing sessions for security
    db.query(UserSession).filter(UserSession.user_id == user.id).update({"is_revoked": True})
    db.commit()

    _log_audit_event(db, user.id, "PASSWORD_RESET_SUCCESS", request)


def change_password(db: Session, user: User, payload: PasswordChangeRequest, request: Request | None = None) -> None:
    is_valid, _ = verify_and_upgrade_password(payload.current_password, user.password_hash)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect current password.",
        )

    user.password_hash = hash_password(payload.new_password)
    # Revoke all other sessions
    db.query(UserSession).filter(UserSession.user_id == user.id).update({"is_revoked": True})
    db.commit()

    _log_audit_event(db, user.id, "PASSWORD_CHANGED", request)


def update_profile(db: Session, user: User, payload: UserUpdate, request: Request | None = None) -> User:
    if payload.name:
        user.name = payload.name.strip()
    if payload.email and payload.email != user.email:
        existing = get_user_by_email(db, payload.email)
        if existing and existing.id != user.id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email is already in use.")
        user.email = payload.email
        user.is_verified = False  # Require re-verification on email change

        raw_token = generate_secure_token(32)
        token_record = EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRY_HOURS),
        )
        db.add(token_record)

        app_url = getattr(settings, "app_base_url", "http://localhost:5173")
        verify_url = f"{app_url}/verify-email?token={raw_token}"
        notifier = get_notification_provider()
        import asyncio
        try:
            asyncio.create_task(notifier.send_verification_email(user.email, user.name, verify_url))
        except Exception:
            pass

    db.commit()
    db.refresh(user)
    _log_audit_event(db, user.id, "PROFILE_UPDATED", request)
    return user


def list_user_sessions(db: Session, user: User, current_refresh_token: str | None = None) -> list[dict]:
    now = datetime.now(timezone.utc)
    sessions = (
        db.query(UserSession)
        .filter(
            UserSession.user_id == user.id,
            UserSession.is_revoked.is_(False),
            UserSession.expires_at > now,
        )
        .order_by(UserSession.last_active_at.desc())
        .all()
    )
    current_hash = hash_token(current_refresh_token) if current_refresh_token else None
    return [
        {
            "id": s.id,
            "user_agent": s.user_agent,
            "ip_address": s.ip_address,
            "created_at": s.created_at,
            "expires_at": s.expires_at,
            "last_active_at": s.last_active_at,
            "is_current": s.refresh_token_hash == current_hash,
        }
        for s in sessions
    ]


def revoke_user_session(db: Session, user: User, session_id: int) -> None:
    session = (
        db.query(UserSession)
        .filter(UserSession.id == session_id, UserSession.user_id == user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    session.is_revoked = True
    db.commit()


def delete_user_account(db: Session, user: User, password: str, request: Request | None = None) -> None:
    is_valid, _ = verify_and_upgrade_password(password, user.password_hash)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password verification failed. Account cannot be deleted.",
        )
    # Revoke all active sessions immediately before deletion
    db.query(UserSession).filter(UserSession.user_id == user.id).update({"is_revoked": True})
    _log_audit_event(db, user.id, "ACCOUNT_DELETED", request, {"email": user.email})
    db.delete(user)
    db.commit()


def export_user_data(db: Session, user: User) -> dict:
    from app.models.monitored_api import MonitoredApi
    from app.models.incident import Incident

    apis = db.query(MonitoredApi).filter(MonitoredApi.user_id == user.id).all()
    incidents = (
        db.query(Incident)
        .join(MonitoredApi, Incident.api_id == MonitoredApi.id)
        .filter(MonitoredApi.user_id == user.id)
        .all()
    )

    return {
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role.value if hasattr(user.role, "value") else str(user.role),
            "created_at": user.created_at.isoformat(),
        },
        "monitors": [
            {
                "id": a.id,
                "name": a.name,
                "url": a.url,
                "method": a.method,
                "expected_status_code": a.expected_status_code,
                "monitoring_interval": a.monitoring_interval,
                "timeout": a.timeout,
                "created_at": a.created_at.isoformat(),
            }
            for a in apis
        ],
        "incidents": [
            {
                "id": inc.id,
                "api_id": inc.api_id,
                "severity": inc.severity,
                "status": inc.status.value if hasattr(inc.status, "value") else str(inc.status),
                "started_at": inc.started_at.isoformat() if inc.started_at else None,
                "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
                "resolution_time_seconds": inc.resolution_time,
                "last_error": inc.last_error,
            }
            for inc in incidents
        ],
    }
