"""Review Round 2 (D1) — M29 admin disable guards, m-T19 auth-service
missing/inactive-user branches, m-T25 session-revoke miss.

Service-level tests on an Alembic-migrated SQLite DB. No HTTP, no network.
"""

from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.modules.m11_accounts import repository
from app.modules.m11_accounts.domain.auth_service import (
    AuthDomainError,
    authenticate_session,
    change_password,
    confirm_password_reset,
    delete_own_account,
    disable_user_account,
    login_user,
    request_password_reset,
    update_own_profile,
    verify_email,
)
from app.modules.m11_accounts.domain.password_hasher import hash_password
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from app.modules.m11_accounts.domain.token_service import generate_opaque_token, hash_token

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]

LIMITS = AuthLimitsConfig(
    login_max_requests=50,
    login_window_seconds=900.0,
    lockout_max_failed_attempts=5,
    lockout_minutes=15,
    reset_max_requests=20,
    reset_window_seconds=3600.0,
)


class RecordingEmailSender:
    """In-memory email capture adapter for service tests."""

    def __init__(self) -> None:
        self.verification_tokens: list[tuple[str, str]] = []
        self.reset_tokens: list[tuple[str, str]] = []

    def send_verification_email(self, to_email: str, token: str) -> None:
        self.verification_tokens.append((to_email, token))

    def send_password_reset_email(self, to_email: str, token: str) -> None:
        self.reset_tokens.append((to_email, token))


@pytest.fixture
def m11_service_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session for auth-service tests."""
    db_file = tmp_path / "m11_service.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        yield db
    engine.dispose()


def _create_user(
    db: Session, *, email: str, role: str = "User", password: str = "Password123"
) -> str:
    row = repository.create_user(
        db,
        name=email.split("@")[0],
        email=email,
        password_hash=hash_password(password),
        role=role,
    )
    db.commit()
    return row.id


def _disable_row(db: Session, user_id: str) -> None:
    row = repository.get_user_by_id(db, user_id)
    assert row is not None
    row.is_active = False
    db.commit()


def _delete_row(db: Session, user_id: str) -> None:
    repository.delete_user_and_tokens(db, user_id)
    db.commit()


# --- M29: admin disable-user safety guards -------------------------------------


def test_admin_disabling_self_is_403(m11_service_db: Session) -> None:
    """M29: an admin disabling their own account is refused (403)."""
    admin_id = _create_user(m11_service_db, email="admin@example.com", role="Admin")
    with pytest.raises(AuthDomainError) as exc_info:
        disable_user_account(m11_service_db, target_user_id=admin_id, actor_user_id=admin_id)
    assert exc_info.value.code == "forbidden"
    assert exc_info.value.status_code == 403


def test_admin_disabling_the_last_active_admin_is_403(m11_service_db: Session) -> None:
    """M29: disabling the last active admin is refused (403)."""
    admin_id = _create_user(m11_service_db, email="admin@example.com", role="Admin")
    actor_id = _create_user(m11_service_db, email="actor@example.com")
    assert repository.count_active_admins(m11_service_db) == 1
    with pytest.raises(AuthDomainError) as exc_info:
        disable_user_account(m11_service_db, target_user_id=admin_id, actor_user_id=actor_id)
    assert exc_info.value.code == "forbidden"
    assert exc_info.value.status_code == 403
    assert repository.get_user_by_id(m11_service_db, admin_id).is_active is True  # type: ignore[union-attr]


def test_admin_disabling_a_non_last_admin_succeeds(m11_service_db: Session) -> None:
    """M29: disabling an admin while another active admin remains succeeds."""
    admin1 = _create_user(m11_service_db, email="admin1@example.com", role="Admin")
    admin2 = _create_user(m11_service_db, email="admin2@example.com", role="Admin")
    assert repository.count_active_admins(m11_service_db) == 2
    disabled = disable_user_account(m11_service_db, target_user_id=admin2, actor_user_id=admin1)
    assert disabled.is_active is False
    assert repository.count_active_admins(m11_service_db) == 1


def test_admin_disabling_a_regular_user_succeeds(m11_service_db: Session) -> None:
    """M29: disabling a non-admin user succeeds (no last-admin guard applies)."""
    admin_id = _create_user(m11_service_db, email="admin@example.com", role="Admin")
    user_id = _create_user(m11_service_db, email="user@example.com")
    disabled = disable_user_account(m11_service_db, target_user_id=user_id, actor_user_id=admin_id)
    assert disabled.is_active is False


# --- m-T19: missing/inactive-user branches ------------------------------------


def test_authenticate_session_with_no_token_or_deleted_user_is_none(
    m11_service_db: Session,
) -> None:
    """m-T19: session auth with no token, a bogus token, or a deleted user is None."""
    assert authenticate_session(m11_service_db, None) is None
    assert authenticate_session(m11_service_db, "bogus-token") is None

    user_id = _create_user(m11_service_db, email="user@example.com")
    _user, raw_token = login_user(
        m11_service_db,
        email="user@example.com",
        password="Password123",
        client_ip="127.0.0.1",
        rate_limiter=AuthRateLimiter(LIMITS),
        previous_session_token=None,
    )
    assert authenticate_session(m11_service_db, raw_token) is not None
    _delete_row(m11_service_db, user_id)
    assert authenticate_session(m11_service_db, raw_token) is None


def test_change_password_for_deleted_or_disabled_user_is_401(
    m11_service_db: Session,
) -> None:
    """m-T19: change-password with a deleted or disabled user id is 401."""
    deleted_id = _create_user(m11_service_db, email="deleted@example.com")
    _delete_row(m11_service_db, deleted_id)
    with pytest.raises(AuthDomainError) as exc_info:
        change_password(
            m11_service_db,
            user_id=deleted_id,
            old_password="Password123",
            new_password="NewPassword123",
            current_session_token="tok",
        )
    assert exc_info.value.code == "unauthorized"
    assert exc_info.value.status_code == 401

    disabled_id = _create_user(m11_service_db, email="disabled@example.com")
    _disable_row(m11_service_db, disabled_id)
    with pytest.raises(AuthDomainError) as exc_info:
        change_password(
            m11_service_db,
            user_id=disabled_id,
            old_password="Password123",
            new_password="NewPassword123",
            current_session_token="tok",
        )
    assert exc_info.value.code == "unauthorized"
    assert exc_info.value.status_code == 401


def test_confirm_password_reset_for_deleted_or_disabled_user_is_400(
    m11_service_db: Session,
) -> None:
    """m-T19: reset-confirm for a token whose user was deleted/disabled is 400."""
    sender = RecordingEmailSender()
    limiter = AuthRateLimiter(LIMITS)
    deleted_id = _create_user(m11_service_db, email="deleted@example.com")
    request_password_reset(
        m11_service_db,
        email="deleted@example.com",
        rate_limiter=limiter,
        email_sender=sender,
        client_ip="127.0.0.1",
    )
    assert len(sender.reset_tokens) == 1
    _delete_row(m11_service_db, deleted_id)
    with pytest.raises(AuthDomainError) as exc_info:
        confirm_password_reset(
            m11_service_db,
            token=sender.reset_tokens[0][1],
            new_password="NewPassword123",
        )
    assert exc_info.value.code == "invalid_token"
    assert exc_info.value.status_code == 400

    sender2 = RecordingEmailSender()
    disabled_id = _create_user(m11_service_db, email="disabled@example.com")
    request_password_reset(
        m11_service_db,
        email="disabled@example.com",
        rate_limiter=limiter,
        email_sender=sender2,
        client_ip="127.0.0.1",
    )
    assert len(sender2.reset_tokens) == 1
    _disable_row(m11_service_db, disabled_id)
    with pytest.raises(AuthDomainError) as exc_info:
        confirm_password_reset(
            m11_service_db,
            token=sender2.reset_tokens[0][1],
            new_password="NewPassword123",
        )
    assert exc_info.value.code == "invalid_token"
    assert exc_info.value.status_code == 400


def test_verify_email_for_deleted_user_is_400(m11_service_db: Session) -> None:
    """m-T19: email verification for a token whose user was deleted is 400."""
    from app.modules.m11_accounts.domain.auth_service import register_user

    sender = RecordingEmailSender()
    register_user(
        m11_service_db,
        name="Verify Me",
        email="verify@example.com",
        password="Password123",
        email_sender=sender,
    )
    assert len(sender.verification_tokens) == 1
    user_row = repository.get_user_by_email(m11_service_db, "verify@example.com")
    assert user_row is not None
    _delete_row(m11_service_db, user_row.id)
    with pytest.raises(AuthDomainError) as exc_info:
        verify_email(m11_service_db, token=sender.verification_tokens[0][1])
    assert exc_info.value.code == "invalid_token"
    assert exc_info.value.status_code == 400


def test_update_profile_for_deleted_or_disabled_user_is_401(
    m11_service_db: Session,
) -> None:
    """m-T19: update-profile with a deleted or disabled user id is 401."""
    deleted_id = _create_user(m11_service_db, email="deleted@example.com")
    _delete_row(m11_service_db, deleted_id)
    with pytest.raises(AuthDomainError) as exc_info:
        update_own_profile(m11_service_db, user_id=deleted_id, name="New Name")
    assert exc_info.value.code == "unauthorized"
    assert exc_info.value.status_code == 401

    disabled_id = _create_user(m11_service_db, email="disabled@example.com")
    _disable_row(m11_service_db, disabled_id)
    with pytest.raises(AuthDomainError) as exc_info:
        update_own_profile(m11_service_db, user_id=disabled_id, name="New Name")
    assert exc_info.value.code == "unauthorized"
    assert exc_info.value.status_code == 401


def test_delete_own_account_for_deleted_user_is_401(m11_service_db: Session) -> None:
    """m-T19: delete-own-account with a deleted user id is 401."""
    deleted_id = _create_user(m11_service_db, email="deleted@example.com")
    _delete_row(m11_service_db, deleted_id)
    with pytest.raises(AuthDomainError) as exc_info:
        delete_own_account(m11_service_db, user_id=deleted_id, confirm=True)
    assert exc_info.value.code == "unauthorized"
    assert exc_info.value.status_code == 401


def test_request_password_reset_for_disabled_user_sends_nothing(
    m11_service_db: Session,
) -> None:
    """m-T19: a reset request for a disabled account sends no email (and leaks nothing)."""
    sender = RecordingEmailSender()
    _create_user(m11_service_db, email="disabled@example.com")
    row = repository.get_user_by_email(m11_service_db, "disabled@example.com")
    assert row is not None
    _disable_row(m11_service_db, row.id)
    request_password_reset(
        m11_service_db,
        email="disabled@example.com",
        rate_limiter=AuthRateLimiter(LIMITS),
        email_sender=sender,
        client_ip="127.0.0.1",
    )
    assert sender.reset_tokens == []


# --- m-T25: revoke miss ---------------------------------------------------------


def test_revoke_session_by_hash_for_missing_session_is_false(
    m11_service_db: Session,
) -> None:
    """m-T25: revoking a session hash that was never issued returns False."""
    assert repository.revoke_session_by_hash(m11_service_db, "no-such-hash") is False


def test_revoke_session_by_hash_for_existing_session_is_true(
    m11_service_db: Session,
) -> None:
    """m-T25: revoking a real session returns True and marks it revoked."""
    from app.modules.m11_accounts.domain.token_service import compute_expiry

    user_id = _create_user(m11_service_db, email="user@example.com")
    raw_token = generate_opaque_token()
    repository.create_session(
        m11_service_db,
        user_id=user_id,
        token_hash=hash_token(raw_token),
        expires_at=compute_expiry(60),
    )
    m11_service_db.commit()
    assert repository.revoke_session_by_hash(m11_service_db, hash_token(raw_token)) is True
    row = repository.get_active_session_by_hash(m11_service_db, hash_token(raw_token))
    assert row is None  # revoked sessions no longer resolve as active
