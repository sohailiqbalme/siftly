"""M11 accounts public Python facade. Other modules import only this file."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.contracts.auth import User
from app.core.config import settings
from app.core.db import get_db
from app.core.security import check_compute_rate_limit, request_client_ip
from app.modules.m11_accounts.adapters.email_sender import DevEmailSender, EmailSender
from app.modules.m11_accounts.domain.api_key_service import authenticate_api_key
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


def extract_api_key(request: Request) -> str | None:
    """Read an API key from a header only (FR-22.4): `X-API-Key` or Bearer.

    A key in a URL/query string is never read. If both headers are
    present they must agree; conflicting credentials are rejected
    (return None) rather than silently preferring one. The value is
    never logged.
    """
    header_key = request.headers.get("x-api-key")
    header_key = header_key.strip() if header_key else None
    bearer_key: str | None = None
    authorization = request.headers.get("authorization")
    if authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() == "bearer" and value.strip():
            bearer_key = value.strip()
    if header_key and bearer_key and header_key != bearer_key:
        return None
    return header_key or bearer_key


def get_optional_api_key_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    """Return the API key's owner if a valid header key is present, else None.

    Rate-limited per IP (`api_key_auth` in config/rate_limits.yaml when
    configured; provisional defaults otherwise — TODO(supervisor)) so
    key guessing is throttled before the hash lookup runs.
    """
    raw_key = extract_api_key(request)
    if raw_key is None:
        return None
    check_compute_rate_limit(
        "api_key_auth",
        request_client_ip(request.client.host if request.client else None),
        default_max_requests=60,
        default_window_seconds=60.0,
    )
    return authenticate_api_key(db, raw_key)


def require_api_key_user(
    user: Annotated[User | None, Depends(get_optional_api_key_user)],
) -> User:
    """Reusable API-key gate (FR-22.4). Rejects missing/revoked keys with 401."""
    if user is None:
        raise AuthDomainError("invalid_api_key", 401)
    return user


__all__ = [
    "AuthDomainError",
    "extract_api_key",
    "get_auth_rate_limiter",
    "get_email_sender",
    "get_optional_api_key_user",
    "get_optional_user",
    "get_session_cookie",
    "require_admin_user",
    "require_api_key_user",
    "require_current_user",
]
