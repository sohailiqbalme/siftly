"""M11 per-user API keys (FR-22.4, FR-23): issue, list, revoke, authenticate.

Rules enforced here:
- The plaintext key is generated once, returned once, and never stored
  or logged; only its SHA-256 hash and a short display prefix persist.
- Every operation is ownership-scoped: another user's key is treated as
  not found, so existence is never leaked across accounts.
- A revoked key, a disabled account, and an unknown key all fail header
  authentication with the same `invalid_api_key` error.
- Issue and revoke write `login_audit` rows (event names
  `api_key_create` / `api_key_revoke`, no key material in the row).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.contracts.auth import User
from app.core.security import generate_api_key, hash_api_key, verify_api_key
from app.modules.m11_accounts import repository
from app.modules.m11_accounts.domain.auth_service import (
    AuthDomainError,
    user_contract_from_row,
)
from app.modules.m11_accounts.domain.token_service import ensure_utc, utc_now
from app.modules.m11_accounts.models import ApiKeyRow

# Characters of the plaintext shown in listings to tell keys apart
# (e.g. "sft_ab12cd34"). The prefix alone cannot authenticate; the
# remaining entropy of the key is what the hash protects.
KEY_PREFIX_LENGTH = 12

# `last_used_at` is refreshed at most this often, so header
# authentication does not write to the database on every request.
_LAST_USED_REFRESH = timedelta(minutes=5)


@dataclass(frozen=True)
class ApiKeyMetadata:
    """Non-secret view of one API key; safe to list and log."""

    id: str
    name: str
    key_prefix: str
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


def _to_metadata(row: ApiKeyRow) -> ApiKeyMetadata:
    return ApiKeyMetadata(
        id=row.id,
        name=row.name,
        key_prefix=row.key_prefix,
        created_at=ensure_utc(row.created_at),
        last_used_at=ensure_utc(row.last_used_at) if row.last_used_at is not None else None,
        revoked_at=ensure_utc(row.revoked_at) if row.revoked_at is not None else None,
    )


def create_api_key(db: Session, *, user_id: str, name: str) -> tuple[ApiKeyMetadata, str]:
    """Issue a key for `user_id`; return (metadata, plaintext shown once)."""
    clean_name = name.strip()
    if not clean_name:
        raise AuthDomainError("validation_error", 422)
    user_row = repository.get_user_by_id(db, user_id)
    if user_row is None or not user_row.is_active:
        raise AuthDomainError("unauthorized", 401)
    raw_key = generate_api_key()
    row = repository.create_api_key(
        db,
        user_id=user_id,
        name=clean_name,
        key_prefix=raw_key[:KEY_PREFIX_LENGTH],
        key_hash=hash_api_key(raw_key),
    )
    repository.record_audit_event(db, user_id=user_id, event="api_key_create", result="success")
    db.commit()
    return _to_metadata(row), raw_key


def list_api_keys(db: Session, *, user_id: str) -> list[ApiKeyMetadata]:
    """List only the caller's own keys, metadata only (never hash or plaintext)."""
    return [_to_metadata(row) for row in repository.list_api_keys_for_user(db, user_id)]


def revoke_api_key(db: Session, *, user_id: str, key_id: str) -> ApiKeyMetadata:
    """Revoke one of the caller's own keys. Idempotent; other users' keys 404."""
    row = repository.get_api_key_for_user(db, user_id=user_id, key_id=key_id)
    if row is None:
        raise AuthDomainError("not_found", 404)
    if repository.revoke_api_key(db, row):
        repository.record_audit_event(db, user_id=user_id, event="api_key_revoke", result="success")
    db.commit()
    return _to_metadata(row)


def authenticate_api_key(db: Session, raw_key: str | None) -> User | None:
    """Resolve the active owner of a header API key, or None if rejected.

    Unknown, revoked, and disabled-account keys all return None so the
    caller raises one identical error. The raw key is hashed for the
    lookup and constant-time compared; it is never logged.
    """
    if not raw_key:
        return None
    row = repository.get_api_key_by_hash(db, hash_api_key(raw_key))
    if row is None or not verify_api_key(raw_key, row.key_hash):
        return None
    if row.revoked_at is not None:
        return None
    user_row = repository.get_user_by_id(db, row.user_id)
    if user_row is None or not user_row.is_active:
        return None
    now = utc_now()
    if row.last_used_at is None or ensure_utc(row.last_used_at) <= now - _LAST_USED_REFRESH:
        row.last_used_at = now
        db.commit()
    return user_contract_from_row(user_row)
