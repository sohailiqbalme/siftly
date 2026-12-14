"""M11 accounts HTTP router (/api/v1/auth/*)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.contracts.auth import User
from app.core.config import settings
from app.core.db import get_db
from app.core.security import check_compute_rate_limit, request_client_ip
from app.modules.m11_accounts.adapters.email_sender import EmailSender
from app.modules.m11_accounts.api import (
    get_auth_rate_limiter,
    get_email_sender,
    get_session_cookie,
    require_admin_user,
    require_current_user,
)
from app.modules.m11_accounts.domain import auth_service
from app.modules.m11_accounts.domain.auth_service import AuthDomainError
from app.modules.m11_accounts.domain.rate_limiter import AuthRateLimiter
from app.modules.m11_accounts.schemas import (
    AuthMessageResponse,
    AuthUserResponse,
    DeleteAccountRequest,
    LoginRequest,
    PasswordChangeRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserListResponse,
    VerifyEmailRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=raw_token,
        max_age=settings.session_expire_minutes * 60,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
        secure=settings.auth_cookie_secure,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.auth_cookie_name,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
        secure=settings.auth_cookie_secure,
        path="/",
    )


@router.post("/register", status_code=201, response_model=AuthUserResponse)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    rate_limiter: Annotated[AuthRateLimiter, Depends(get_auth_rate_limiter)],
    email_sender: Annotated[EmailSender, Depends(get_email_sender)],
) -> AuthUserResponse:
    """Create a new User account and issue an email-verification link (FR-19.1)."""
    client_ip = request.client.host if request.client is not None else "unknown"
    if not rate_limiter.allow_register(client_ip, payload.email):
        raise AuthDomainError("rate_limited", 429)
    user = auth_service.register_user(
        db,
        name=payload.name,
        email=payload.email,
        password=payload.password,
        email_sender=email_sender,
    )
    return AuthUserResponse(user=user)


@router.post("/login", response_model=AuthUserResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    rate_limiter: Annotated[AuthRateLimiter, Depends(get_auth_rate_limiter)],
) -> AuthUserResponse:
    """Verify credentials and set an HttpOnly session cookie (FR-19.2)."""
    client_ip = request.client.host if request.client is not None else "unknown"
    previous_token = get_session_cookie(request)
    user, raw_session_token = auth_service.login_user(
        db,
        email=payload.email,
        password=payload.password,
        client_ip=client_ip,
        rate_limiter=rate_limiter,
        previous_session_token=previous_token,
    )
    _set_session_cookie(response, raw_session_token)
    return AuthUserResponse(user=user)


@router.post("/logout", response_model=AuthMessageResponse)
def logout(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_current_user)],
) -> AuthMessageResponse:
    """Invalidate session server-side and clear cookie (FR-19.3)."""
    raw_token = get_session_cookie(request)
    if not raw_token:
        raise AuthDomainError("unauthorized", 401)
    auth_service.logout_user(db, user=current_user, raw_session_token=raw_token)
    _clear_session_cookie(response)
    return AuthMessageResponse(
        message="Logged out successfully.",
        message_ur="کامیابی سے لاگ آؤٹ ہو گیا۔",
    )


@router.post("/password/change", response_model=AuthMessageResponse)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_current_user)],
) -> AuthMessageResponse:
    """Verify current password and update to a new password (FR-19.4, per-IP rate limited)."""
    check_compute_rate_limit(
        "password_change",
        request_client_ip(request.client.host if request.client else None),
        default_max_requests=10,
        default_window_seconds=900.0,
    )
    raw_token = get_session_cookie(request) or ""
    auth_service.change_password(
        db,
        user_id=current_user.id,
        old_password=payload.old_password,
        new_password=payload.new_password,
        current_session_token=raw_token,
    )
    return AuthMessageResponse(
        message="Password updated successfully.",
        message_ur="پاس ورڈ کامیابی سے تبدیل ہو گیا۔",
    )


@router.post("/password/reset-request", response_model=AuthMessageResponse)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    rate_limiter: Annotated[AuthRateLimiter, Depends(get_auth_rate_limiter)],
    email_sender: Annotated[EmailSender, Depends(get_email_sender)],
) -> AuthMessageResponse:
    """Request a password-reset link; response is identical for unknown emails (FR-19.5)."""
    client_ip = request.client.host if request.client is not None else "unknown"
    auth_service.request_password_reset(
        db,
        email=payload.email,
        rate_limiter=rate_limiter,
        email_sender=email_sender,
        client_ip=client_ip,
    )
    return AuthMessageResponse(
        message="If an account with that email exists, a reset link has been sent.",
        message_ur="اگر اس ای میل پر اکاؤنٹ موجود ہے تو ری سیٹ لنک بھیج دیا گیا ہے۔",
    )


@router.post("/password/reset-confirm", response_model=AuthMessageResponse)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    rate_limiter: Annotated[AuthRateLimiter, Depends(get_auth_rate_limiter)],
) -> AuthMessageResponse:
    """Confirm a single-use password-reset token and set a new password (FR-19.5)."""
    client_ip = request.client.host if request.client is not None else "unknown"
    if not rate_limiter.allow_token_attempt(client_ip, payload.token):
        raise AuthDomainError("rate_limited", 429)
    auth_service.confirm_password_reset(
        db,
        token=payload.token,
        new_password=payload.new_password,
    )
    return AuthMessageResponse(
        message="Password reset successfully.",
        message_ur="پاس ورڈ کامیابی سے ری سیٹ ہو گیا۔",
    )


@router.post("/verify-email", response_model=AuthUserResponse)
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    rate_limiter: Annotated[AuthRateLimiter, Depends(get_auth_rate_limiter)],
) -> AuthUserResponse:
    """Verify email address via single-use expiring token (FR-19.11)."""
    client_ip = request.client.host if request.client is not None else "unknown"
    if not rate_limiter.allow_token_attempt(client_ip, payload.token):
        raise AuthDomainError("rate_limited", 429)
    user = auth_service.verify_email(db, token=payload.token)
    return AuthUserResponse(user=user)


@router.get("/me", response_model=AuthUserResponse)
def get_me(
    current_user: Annotated[User, Depends(require_current_user)],
) -> AuthUserResponse:
    """Return the authenticated user's own profile (FR-19.6)."""
    return AuthUserResponse(user=current_user)


@router.patch("/me", response_model=AuthUserResponse)
def update_me(
    payload: UpdateProfileRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_current_user)],
) -> AuthUserResponse:
    """Update only the authenticated user's own name, bio, or language (FR-19.6)."""
    user = auth_service.update_own_profile(
        db,
        user_id=current_user.id,
        name=payload.name,
        bio=payload.bio,
        language_preference=payload.language_preference,
    )
    return AuthUserResponse(user=user)


@router.delete("/me", response_model=AuthMessageResponse)
def delete_me(
    payload: DeleteAccountRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_current_user)],
) -> AuthMessageResponse:
    """Delete own account after explicit confirmation; retains audit log (FR-19.7)."""
    auth_service.delete_own_account(db, user_id=current_user.id, confirm=payload.confirm)
    _clear_session_cookie(response)
    return AuthMessageResponse(
        message="Account deleted successfully.",
        message_ur="اکاؤنٹ کامیابی سے حذف کر دیا گیا۔",
    )


@router.get("/users", response_model=UserListResponse)
def admin_list_users(
    db: Annotated[Session, Depends(get_db)],
    _admin: Annotated[User, Depends(require_admin_user)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> UserListResponse:
    """List users, paginated (Admin role only, FR-19.8; m-P3-27)."""
    return UserListResponse(users=auth_service.list_all_users(db, limit=limit, offset=offset))


@router.post("/users/{user_id}/disable", response_model=AuthUserResponse)
def admin_disable_user(
    user_id: str,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin_user)],
) -> AuthUserResponse:
    """Disable a user account and revoke all active sessions (Admin role only, FR-19.8)."""
    user = auth_service.disable_user_account(
        db,
        target_user_id=user_id,
        actor_user_id=admin.id,
    )
    return AuthUserResponse(user=user)
