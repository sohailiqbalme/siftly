"""M11 opaque session/one-time token generation, SHA-256 hashing, and UTC expiry helpers."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta


def utc_now() -> datetime:
    """Return current timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def generate_opaque_token() -> str:
    """Generate a high-entropy URL-safe random token (raw token never stored in DB)."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of an opaque token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def compute_expiry(minutes: int, now: datetime | None = None) -> datetime:
    """Return UTC expiration timestamp `minutes` from `now`."""
    base = ensure_utc(now) if now is not None else utc_now()
    return base + timedelta(minutes=minutes)
