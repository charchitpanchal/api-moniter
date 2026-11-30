from typing import List
import secrets
from fastapi import APIRouter, Depends, Request, Response, status, Cookie, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.db.database import get_db
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    UserOut,
    UserUpdate,
    PasswordChangeRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
    ResendVerificationRequest,
    SessionOut,
    Token,
    GoogleAuthRequest,
)
from app.services import auth_service
from app.api.dependencies import get_current_user
from app.models.user import User
from app.cache.rate_limiter import check_rate_limit
from app.core.config import settings

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

REFRESH_COOKIE_NAME = "refresh_token"
IS_PRODUCTION = getattr(settings, "environment", "development") == "production"


class DeleteAccountRequest(BaseModel):
    password: str


def _set_refresh_cookie(response: Response, refresh_token: str, max_age: int):
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=IS_PRODUCTION,
        samesite="lax",
        max_age=max_age,
        path="/",
    )
    # Double-submit CSRF protection token cookie readable by frontend
    response.set_cookie(
        key="XSRF-TOKEN",
        value=secrets.token_hex(24),
        httponly=False,
        secure=IS_PRODUCTION,
        samesite="lax",
        max_age=max_age,
        path="/",
    )


def _clear_refresh_cookie(response: Response):
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=IS_PRODUCTION,
        samesite="lax",
    )
    response.delete_cookie(
        key="XSRF-TOKEN",
        path="/",
        httponly=False,
        secure=IS_PRODUCTION,
        samesite="lax",
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    await check_rate_limit(f"rate_limit:register:{client_ip}", max_requests=10, window_seconds=60)
    return auth_service.register_user(db, payload, request)


@router.post("/login", response_model=Token)
async def login(
    payload: UserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    await check_rate_limit(f"rate_limit:login:{client_ip}", max_requests=10, window_seconds=60)

    access_token, refresh_token, user, max_age = auth_service.login_user_with_session(db, payload, request)
    _set_refresh_cookie(response, refresh_token, max_age)

    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


@router.post("/google", response_model=Token)
async def google_login(
    payload: GoogleAuthRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticates or signs up users via verified Google OAuth ID tokens."""
    client_ip = request.client.host if request.client else "unknown"
    await check_rate_limit(f"rate_limit:google_login:{client_ip}", max_requests=10, window_seconds=60)

    access_token, refresh_token, user, max_age = await auth_service.authenticate_google_user(
        db, payload.credential, request
    )
    _set_refresh_cookie(response, refresh_token, max_age)

    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


@router.get("/csrf-token")
def get_csrf_token(response: Response):
    """Sets and returns an anti-CSRF token cookie (Double Submit pattern)."""
    import secrets
    csrf_token = secrets.token_hex(24)
    response.set_cookie(
        key="XSRF-TOKEN",
        value=csrf_token,
        httponly=False,  # Readable by frontend JS to set X-CSRF-Token header
        secure=IS_PRODUCTION,
        samesite="lax",
        path="/",
    )
    return {"csrf_token": csrf_token}


@router.post("/refresh", response_model=Token)
async def refresh_token(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    xsrf_token: str | None = Cookie(default=None, alias="XSRF-TOKEN"),
):
    """Refreshes the access token silently using rotating HttpOnly refresh cookie."""
    client_ip = request.client.host if request.client else "unknown"
    await check_rate_limit(f"rate_limit:refresh:{client_ip}", max_requests=30, window_seconds=60)

    # Double-submit CSRF verification for cookie-authenticated refresh requests
    if xsrf_token:
        header_csrf = request.headers.get("x-csrf-token") or request.headers.get("x-xsrf-token")
        if not header_csrf or header_csrf != xsrf_token:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF token validation failed")

    new_access_token, new_refresh_token, max_age = auth_service.refresh_session_token(
        db, refresh_token, request
    )
    _set_refresh_cookie(response, new_refresh_token, max_age)

    return Token(
        access_token=new_access_token,
        token_type="bearer",
    )


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    xsrf_token: str | None = Cookie(default=None, alias="XSRF-TOKEN"),
):
    # Double-submit CSRF verification for cookie-authenticated logout requests
    if xsrf_token:
        header_csrf = request.headers.get("x-csrf-token") or request.headers.get("x-xsrf-token")
        if not header_csrf or header_csrf != xsrf_token:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF token validation failed")

    # Server-side access token revocation (JTI blacklist)
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token_str = auth_header[7:].strip()
        auth_service.revoke_access_token(db, token_str)

    auth_service.logout_session(db, refresh_token, request)
    _clear_refresh_cookie(response)
    return {"message": "Logged out successfully"}


@router.post("/logout-all")
async def logout_all(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token_str = auth_header[7:].strip()
        auth_service.revoke_access_token(db, token_str)

    auth_service.logout_all_sessions(db, current_user, request)
    _clear_refresh_cookie(response)
    return {"message": "All sessions terminated successfully"}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserOut)
def update_profile(
    payload: UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return auth_service.update_profile(db, current_user, payload, request)


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    auth_service.change_password(db, current_user, payload, request)
    return {"message": "Password changed successfully"}


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    await check_rate_limit(f"rate_limit:forgot_pw:{client_ip}", max_requests=5, window_seconds=60)
    auth_service.request_password_reset(db, payload.email, request)
    return {"message": "If that email address exists in our system, we have sent instructions to reset your password."}


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    auth_service.reset_password(db, payload, request)
    return {"message": "Password has been reset successfully. You may now log in with your new password."}


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    auth_service.verify_user_email(db, payload.token)
    return {"message": "Email verified successfully"}


@router.post("/resend-verification")
async def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    await check_rate_limit(f"rate_limit:resend_verif:{client_ip}", max_requests=5, window_seconds=60)
    auth_service.resend_verification_email(db, payload.email)
    return {"message": "If unverified, a new verification link has been sent."}


@router.get("/sessions", response_model=List[SessionOut])
def list_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
):
    return auth_service.list_user_sessions(db, current_user, refresh_token)


@router.delete("/sessions/{session_id}")
def revoke_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    auth_service.revoke_user_session(db, current_user, session_id)
    return {"message": "Session revoked"}


@router.delete("/account")
def delete_account(
    payload: DeleteAccountRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    auth_service.delete_user_account(db, current_user, payload.password, request)
    _clear_refresh_cookie(response)
    return {"message": "Account deleted permanently"}


@router.get("/export-data")
def export_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = auth_service.export_user_data(db, current_user)
    return JSONResponse(
        content=data,
        headers={"Content-Disposition": f"attachment; filename=user_export_{current_user.id}.json"},
    )
