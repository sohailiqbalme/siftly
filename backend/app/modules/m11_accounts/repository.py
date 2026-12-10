"""M11 accounts database repository (ORM/parameterized queries only)."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.modules.m11_accounts.domain.token_service import ensure_utc, utc_now
from app.modules.m11_accounts.models import (
    LoginAuditRow,
    OneTimeTokenRow,
    UserRow,
    UserSessionRow,
)


def get_user_by_id(db: Session, user_id: str) -> UserRow | None:
    """Fetch a user by ID."""
    return db.get(UserRow, user_id)


def get_user_by_email(db: Session, email: str) -> UserRow | None:
    """Fetch a user by normalized email."""
    stmt = select(UserRow).where(UserRow.email == email)
    return db.scalars(stmt).first()


def list_users(db: Session, *, limit: int = 50, offset: int = 0) -> list[UserRow]:
    """Return user rows ordered by creation time, paginated (m-P3-27).

    Defaults to the first 50 rows; callers pass a smaller limit or a
    non-zero offset to page through larger user lists.
    """
    stmt = select(UserRow).order_by(UserRow.created_at.asc()).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


def create_user(
    db: Session,
    *,
    name: str,
    email: str,
    password_hash: str,
    role: str = "User",
) -> UserRow:
    """Insert a new user row."""
    row = UserRow(
        id=str(uuid.uuid4()),
        name=name,
        email=email,
        password_hash=password_hash,
        role=role,
        bio="",
        language_preference="en",
        email_verified=False,
        is_active=True,
        failed_login_count=0,
        locked_until=None,
        created_at=utc_now(),
    )
    db.add(row)
    db.flush()
    return row


def delete_user_and_tokens(db: Session, user_id: str) -> None:
    """Delete user, sessions, and one-time tokens; retain login_audit rows (FR-19.7)."""
    db.execute(delete(UserSessionRow).where(UserSessionRow.user_id == user_id))
    db.execute(delete(OneTimeTokenRow).where(OneTimeTokenRow.user_id == user_id))
    db.execute(delete(UserRow).where(UserRow.id == user_id))


def create_session(
    db: Session,
    *,
    user_id: str,
    token_hash: str,
    expires_at: datetime,
) -> UserSessionRow:
    """Persist a hashed server-side session."""
    row = UserSessionRow(
        id=str(uuid.uuid4()),
        token_hash=token_hash,
        user_id=user_id,
        expires_at=expires_at,
        revoked_at=None,
        created_at=utc_now(),
    )
    db.add(row)
    db.flush()
    return row


def get_active_session_by_hash(
    db: Session,
    token_hash: str,
    now: datetime | None = None,
) -> UserSessionRow | None:
    """Return session row only if unrevoked and unexpired."""
    stmt = select(UserSessionRow).where(UserSessionRow.token_hash == token_hash)
    session = db.scalars(stmt).first()
    if session is None or session.revoked_at is not None:
        return None
    current = ensure_utc(now) if now is not None else utc_now()
    if ensure_utc(session.expires_at) <= current:
        return None
    return session


def revoke_session_by_hash(db: Session, token_hash: str) -> bool:
    """Mark a session revoked server-side. Returns True if a session existed."""
    stmt = select(UserSessionRow).where(UserSessionRow.token_hash == token_hash)
    session = db.scalars(stmt).first()
    if session is None:
        return False
    if session.revoked_at is None:
        session.revoked_at = utc_now()
    return True


def revoke_all_user_sessions(
    db: Session,
    user_id: str,
    exclude_token_hash: str | None = None,
) -> None:
    """Revoke all active sessions for `user_id` (optionally keeping current session)."""
    stmt = select(UserSessionRow).where(
        UserSessionRow.user_id == user_id,
        UserSessionRow.revoked_at.is_(None),
    )
    now = utc_now()
    for session in db.scalars(stmt).all():
        if exclude_token_hash is not None and session.token_hash == exclude_token_hash:
            continue
        session.revoked_at = now


def create_one_time_token(
    db: Session,
    *,
    user_id: str,
    token_hash: str,
    purpose: str,
    expires_at: datetime,
) -> OneTimeTokenRow:
    """Persist a single-use expiring verification or password-reset token hash."""
    row = OneTimeTokenRow(
        id=str(uuid.uuid4()),
        token_hash=token_hash,
        user_id=user_id,
        purpose=purpose,
        expires_at=expires_at,
        used_at=None,
        created_at=utc_now(),
    )
    db.add(row)
    db.flush()
    return row


def count_active_admins(db: Session) -> int:
    """Return the number of active Admin-role users (last-admin guard, FR-19.8)."""
    stmt = select(func.count()).where(
        UserRow.role == "Admin",
        UserRow.is_active.is_(True),
    )
    return int(db.scalars(stmt).one())


def consume_one_time_token(
    db: Session,
    *,
    token_hash: str,
    purpose: str,
    now: datetime | None = None,
) -> OneTimeTokenRow | None:
    """Atomically validate and mark used a single-use token if unused and unexpired.

    One UPDATE ... WHERE used_at IS NULL ... RETURNING statement, so two
    concurrent consumes cannot both succeed (M2 review fix).
    """
    current = ensure_utc(now) if now is not None else utc_now()
    stmt = (
        update(OneTimeTokenRow)
        .where(
            OneTimeTokenRow.token_hash == token_hash,
            OneTimeTokenRow.purpose == purpose,
            OneTimeTokenRow.used_at.is_(None),
            OneTimeTokenRow.expires_at > current,
        )
        .values(used_at=current)
        .returning(OneTimeTokenRow)
    )
    return db.execute(stmt).scalars().first()


def record_audit_event(
    db: Session,
    *,
    user_id: str,
    event: str,
    result: str,
) -> LoginAuditRow:
    """Write an entry to login_audit (no personal data beyond user_id)."""
    row = LoginAuditRow(
        id=str(uuid.uuid4()),
        user_id=user_id,
        event=event,
        time=utc_now(),
        result=result,
    )
    db.add(row)
    db.flush()
    return row
