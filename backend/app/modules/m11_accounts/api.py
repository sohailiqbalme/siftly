"""M11 accounts public Python facade. Other modules import only this file."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.contracts.auth import User
from app.core.config import settings
from app.core.db import get_db
from app.modules.m11_accounts.adapters.email_sender import DevEmailSender, EmailSender
from app.modules.m11_accounts.domain.auth_service import AuthDomainError, authenticate_session
from app.modules.m11_accounts.domain.rate_limiter import AuthRateLimiter

_SHARED_RATE_LIMITER = AuthRateLimiter()
_SHARED_EMAIL_SENDER = DevEmailSender()


def get_auth_rate_limiter() -> AuthRateLimiter:
    """Return the shared auth rate-limiter instance (overridable in tests)."""
    return _SHARED_RATE_LIMITER


def get_email_sender() -> EmailSender:
    """Return the configured outbound email adapter (overridable in tests)."""
    return _SHARED_EMAIL_SENDER


def get_session_cookie(request: Request) -> str | None:
    """Read the opaque session token from the HttpOnly cookie only (never URLs)."""
    return request.cookies.get(settings.auth_cookie_name)


def get_optional_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    """Return the authenticated User if a valid session cookie is present, else None."""
    raw_token = get_session_cookie(request)
    return authenticate_session(db, raw_token)


def require_current_user(
    user: Annotated[User | None, Depends(get_optional_user)],
) -> User:
    """Reusable login gate (FR-19.9). Rejects unauthenticated requests with 401."""
    if user is None:
        raise AuthDomainError("unauthorized", 401)
    return user


def require_admin_user(
    user: Annotated[User, Depends(require_current_user)],
) -> User:
    """Single-place Admin role gate (FR-19.8). Rejects non-admins with 403."""
    if user.role != "Admin":
        raise AuthDomainError("forbidden", 403)
    return user


__all__ = [
    "AuthDomainError",
    "get_auth_rate_limiter",
    "get_email_sender",
    "get_optional_user",
    "get_session_cookie",
    "require_admin_user",
    "require_current_user",
]
