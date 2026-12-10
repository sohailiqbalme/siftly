"""Integration tests for M11 (FR-19.1 to FR-19.11) using Alembic-migrated SQLite DB."""

from collections.abc import Generator
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.auth import User
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m11_accounts.api import (
    get_auth_rate_limiter,
    get_email_sender,
    require_current_user,
)
from app.modules.m11_accounts.domain.password_hasher import hash_password
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from app.modules.m11_accounts.models import LoginAuditRow, UserRow

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


class RecordingEmailSender:
    """In-memory email capture adapter for integration tests."""

    def __init__(self) -> None:
        self.verification_tokens: list[tuple[str, str]] = []
        self.reset_tokens: list[tuple[str, str]] = []

    def send_verification_email(self, to_email: str, token: str) -> None:
        self.verification_tokens.append((to_email, token))

    def send_password_reset_email(self, to_email: str, token: str) -> None:
        self.reset_tokens.append((to_email, token))


@pytest.fixture
def auth_test_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI], None, None]:
    """Provide an Alembic-migrated SQLite DB, FastAPI TestClient, and email capture."""
    db_file = tmp_path / "m11_integration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    email_sender = RecordingEmailSender()
    rate_limiter = AuthRateLimiter(
        AuthLimitsConfig(
            login_max_requests=50,
            login_window_seconds=900.0,
            lockout_max_failed_attempts=5,
            lockout_minutes=15,
            reset_max_requests=20,
            reset_window_seconds=3600.0,
        )
    )

    app = create_app()

    @app.get("/api/v1/protected-sample")
    def protected_sample(
        current_user: Annotated[User, Depends(require_current_user)],
    ) -> dict[str, str]:
        return {"user_id": current_user.id}

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_email_sender] = lambda: email_sender
    app.dependency_overrides[get_auth_rate_limiter] = lambda: rate_limiter

    with TestClient(app) as client:
        yield client, testing_session, email_sender, app

    engine.dispose()


def test_full_user_lifecycle_register_verify_login_profile_change_reset_logout_delete(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """Covers FR-19.1, 19.2, 19.3, 19.4, 19.5, 19.6, 19.7, 19.9, 19.11 end to end."""
    client, testing_session, email_sender, _app = auth_test_env

    # 1. Protected route rejects guest
    assert client.get("/api/v1/protected-sample").status_code == 401

    # 2. Register + duplicate email rejection (FR-19.1)
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Umar Hassan", "email": "Umar@Example.com", "password": "Password123"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]
    assert reg.json()["user"]["email"] == "umar@example.com"
    assert reg.json()["user"]["email_verified"] is False
    assert len(email_sender.verification_tokens) == 1

    dup = client.post(
        "/api/v1/auth/register",
        json={"name": "Dup", "email": "umar@example.com", "password": "Password123"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"] == "email_exists"

    # 3. Verify email (FR-19.11)
    _, verify_tok = email_sender.verification_tokens[0]
    ver = client.post("/api/v1/auth/verify-email", json={"token": verify_tok})
    assert ver.status_code == 200
    assert ver.json()["user"]["email_verified"] is True

    # 4. Login -> protected route -> profile view/update (FR-19.2, 19.6, 19.9)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "umar@example.com", "password": "Password123"},
    )
    assert login.status_code == 200
    assert client.get("/api/v1/protected-sample").status_code == 200

    # m-T01: an authenticated GET /me returns the logged-in user's profile.
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["id"] == user_id
    assert me.json()["user"]["email"] == "umar@example.com"

    patch = client.patch(
        "/api/v1/auth/me",
        json={"name": "Umar H.", "bio": "BSCS Student", "language_preference": "ur"},
    )
    assert patch.status_code == 200
    assert patch.json()["user"]["language_preference"] == "ur"

    # 5. Password change (FR-19.4)
    bad_pw = client.post(
        "/api/v1/auth/password/change",
        json={"old_password": "WrongPassword", "new_password": "NewPassword123"},
    )
    assert bad_pw.status_code == 400
    good_pw = client.post(
        "/api/v1/auth/password/change",
        json={"old_password": "Password123", "new_password": "NewPassword123"},
    )
    assert good_pw.status_code == 200

    # 6. Logout invalidates session server-side (FR-19.3)
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/protected-sample").status_code == 401

    # 7. Password reset request identical for unknown vs known email (FR-19.5)
    unknown_reset = client.post(
        "/api/v1/auth/password/reset-request",
        json={"email": "nobody@example.com"},
    )
    known_reset = client.post(
        "/api/v1/auth/password/reset-request",
        json={"email": "umar@example.com"},
    )
    assert unknown_reset.status_code == 200
    assert known_reset.status_code == 200
    assert unknown_reset.json() == known_reset.json()
    _, reset_tok = email_sender.reset_tokens[0]

    assert (
        client.post(
            "/api/v1/auth/password/reset-confirm",
            json={"token": reset_tok, "new_password": "ResetPassword123"},
        ).status_code
        == 200
    )
    # Single-use token rejected on second attempt
    assert (
        client.post(
            "/api/v1/auth/password/reset-confirm",
            json={"token": reset_tok, "new_password": "AnotherPassword123"},
        ).status_code
        == 400
    )

    # 8. Login with reset password -> delete account requires confirmation, retains audit (FR-19.7)
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "umar@example.com", "password": "ResetPassword123"},
        ).status_code
        == 200
    )
    assert client.request("DELETE", "/api/v1/auth/me", json={"confirm": False}).status_code == 400
    assert client.request("DELETE", "/api/v1/auth/me", json={"confirm": True}).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401

    with testing_session() as db:
        assert db.get(UserRow, user_id) is None
        audits = list(
            db.scalars(select(LoginAuditRow).where(LoginAuditRow.user_id == user_id)).all()
        )
        assert len(audits) >= 5


def test_admin_can_list_and_disable_while_non_admin_is_forbidden(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """Covers FR-19.8 role boundaries and account disabling."""
    client, testing_session, _email_sender, _app = auth_test_env

    # Create standard user via API
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Farhan", "email": "farhan@example.com", "password": "Password123"},
    )
    target_id = reg.json()["user"]["id"]

    # Non-admin user receives 403 on admin routes
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "farhan@example.com", "password": "Password123"},
        ).status_code
        == 200
    )
    assert client.get("/api/v1/auth/users").status_code == 403
    assert client.post(f"/api/v1/auth/users/{target_id}/disable").status_code == 403
    client.post("/api/v1/auth/logout")

    # Seed an Admin row directly (simulating create_admin CLI)
    with testing_session() as db:
        from app.modules.m11_accounts import repository

        repository.create_user(
            db,
            name="Admin",
            email="admin@example.com",
            password_hash=hash_password("AdminPass123"),
            role="Admin",
        )
        db.commit()

    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123"},
        ).status_code
        == 200
    )
    users_res = client.get("/api/v1/auth/users")
    assert users_res.status_code == 200
    assert len(users_res.json()["users"]) == 2

    disable_res = client.post(f"/api/v1/auth/users/{target_id}/disable")
    assert disable_res.status_code == 200
    assert disable_res.json()["user"]["is_active"] is False

    # Disabled user cannot log in
    client.post("/api/v1/auth/logout")
    disabled_login = client.post(
        "/api/v1/auth/login",
        json={"email": "farhan@example.com", "password": "Password123"},
    )
    assert disabled_login.status_code == 401
    assert disabled_login.json()["error"] == "invalid_credentials"


def test_admin_list_users_paginates_with_limit_and_offset(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """m-P3-27: GET /api/v1/auth/users honours limit/offset (default limit 50).

    The response shape is unchanged ({"users": [...]}); paging just caps
    how many rows one call returns.
    """
    client, testing_session, _email_sender, _app = auth_test_env

    for name, email in (
        ("Farhan", "farhan@example.com"),
        ("Umar", "umar@example.com"),
        ("Atif", "atif@example.com"),
    ):
        assert (
            client.post(
                "/api/v1/auth/register",
                json={"name": name, "email": email, "password": "Password123"},
            ).status_code
            == 201
        )
    _seed_admin(testing_session)
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123"},
        ).status_code
        == 200
    )

    default_res = client.get("/api/v1/auth/users")
    assert default_res.status_code == 200
    default_emails = [user["email"] for user in default_res.json()["users"]]
    assert len(default_emails) == 4

    first_page = client.get("/api/v1/auth/users", params={"limit": 2})
    assert first_page.status_code == 200
    first_emails = [user["email"] for user in first_page.json()["users"]]
    assert len(first_emails) == 2

    second_page = client.get("/api/v1/auth/users", params={"limit": 2, "offset": 2})
    assert second_page.status_code == 200
    second_emails = [user["email"] for user in second_page.json()["users"]]
    assert len(second_emails) == 2
    assert sorted(first_emails + second_emails) == sorted(default_emails)

    beyond = client.get("/api/v1/auth/users", params={"limit": 2, "offset": 4})
    assert beyond.status_code == 200
    assert beyond.json()["users"] == []

    assert client.get("/api/v1/auth/users", params={"limit": 101}).status_code == 422
    assert client.get("/api/v1/auth/users", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/auth/users", params={"offset": -1}).status_code == 422


def _seed_admin(
    testing_session: sessionmaker[Session],
    *,
    email: str = "admin@example.com",
) -> None:
    """Seed one Admin row directly (simulating create_admin CLI)."""
    from app.modules.m11_accounts import repository

    with testing_session() as db:
        repository.create_user(
            db,
            name="Admin",
            email=email,
            password_hash=hash_password("AdminPass123"),
            role="Admin",
        )
        db.commit()


def _register_and_login(
    client: TestClient,
    *,
    name: str = "Test User",
    email: str = "user@example.com",
    password: str = "Password123",
    verify: bool = False,
    email_sender: RecordingEmailSender | None = None,
) -> str:
    """Register (optionally verify) and log in; return the user id."""
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    user_id = str(reg.json()["user"]["id"])
    if verify:
        assert email_sender is not None
        _, verify_tok = email_sender.verification_tokens[-1]
        assert (
            client.post("/api/v1/auth/verify-email", json={"token": verify_tok}).status_code == 200
        )
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return user_id


def test_login_when_unverified_returns_401_and_records_unverified_audit(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M22: with auth_require_verified_email on, unverified login -> 401 + 'unverified' audit."""
    client, testing_session, _email_sender, _app = auth_test_env
    monkeypatch.setattr(settings, "auth_require_verified_email", True)

    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Unverified", "email": "unv@example.com", "password": "Password123"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "unv@example.com", "password": "Password123"},
    )
    assert login.status_code == 401
    assert login.json()["error"] == "invalid_credentials"

    with testing_session() as db:
        audits = list(
            db.scalars(
                select(LoginAuditRow).where(
                    LoginAuditRow.user_id == user_id,
                    LoginAuditRow.event == "login_failed",
                )
            ).all()
        )
    assert any(audit.result == "unverified" for audit in audits)


def test_register_validation_via_http_returns_422(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """T1: blank name, bad email, short password each -> 422 on POST /auth/register."""
    client, _testing_session, _email_sender, _app = auth_test_env

    blank_name = client.post(
        "/api/v1/auth/register",
        json={"name": " ", "email": "valid@example.com", "password": "Password123"},
    )
    assert blank_name.status_code == 422
    assert blank_name.json()["error"] == "validation_error"

    bad_email = client.post(
        "/api/v1/auth/register",
        json={"name": "Valid Name", "email": "not-an-email", "password": "Password123"},
    )
    assert bad_email.status_code == 422
    assert bad_email.json()["error"] == "validation_error"

    short_password = client.post(
        "/api/v1/auth/register",
        json={"name": "Valid Name", "email": "valid2@example.com", "password": "short"},
    )
    assert short_password.status_code == 422


def test_change_password_and_reset_confirm_reject_short_new_password(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """T2: valid old + 'short' new -> 422 on change; valid token + 'short' new -> 422 on confirm."""
    client, _testing_session, email_sender, _app = auth_test_env
    _register_and_login(
        client,
        name="T2 User",
        email="t2@example.com",
        verify=True,
        email_sender=email_sender,
    )

    change = client.post(
        "/api/v1/auth/password/change",
        json={"old_password": "Password123", "new_password": "short"},
    )
    assert change.status_code == 422

    assert (
        client.post("/api/v1/auth/password/reset-request", json={"email": "t2@example.com"})
    ).status_code == 200
    _, reset_tok = email_sender.reset_tokens[-1]
    confirm = client.post(
        "/api/v1/auth/password/reset-confirm",
        json={"token": reset_tok, "new_password": "short"},
    )
    assert confirm.status_code == 422


def test_session_cookie_rejected_after_admin_disables_account(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """T3: log in, admin disables the account, reusing the old session cookie -> 401."""
    client, testing_session, _email_sender, app = auth_test_env
    target_id = _register_and_login(client, name="Victim", email="victim@example.com")
    assert client.cookies.get(settings.auth_cookie_name)

    _seed_admin(testing_session)
    admin_client = TestClient(app)
    assert (
        admin_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123"},
        ).status_code
        == 200
    )
    assert admin_client.post(f"/api/v1/auth/users/{target_id}/disable").status_code == 200

    assert client.get("/api/v1/auth/me").status_code == 401


def test_admin_disable_unknown_user_returns_404(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """T4: admin POST /auth/users/<random-uuid>/disable -> 404 not_found."""
    client, testing_session, _email_sender, _app = auth_test_env
    _seed_admin(testing_session)
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123"},
        ).status_code
        == 200
    )
    res = client.post(f"/api/v1/auth/users/{uuid4()}/disable")
    assert res.status_code == 404
    assert res.json()["error"] == "not_found"


def test_update_profile_blank_name_returns_422(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """T5: PATCH /auth/me with {'name': ' '} -> 422."""
    client, _testing_session, _email_sender, _app = auth_test_env
    _register_and_login(client, name="T5 User", email="t5@example.com")
    res = client.patch("/api/v1/auth/me", json={"name": " "})
    assert res.status_code == 422
    assert res.json()["error"] == "validation_error"


def test_reset_token_for_deleted_user_returns_invalid_token(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """T36: reset-confirm with a token whose user was deleted -> 400 invalid_token."""
    client, _testing_session, email_sender, _app = auth_test_env
    _register_and_login(
        client,
        name="Gone User",
        email="gone@example.com",
        verify=True,
        email_sender=email_sender,
    )
    assert (
        client.post("/api/v1/auth/password/reset-request", json={"email": "gone@example.com"})
    ).status_code == 200
    _, reset_tok = email_sender.reset_tokens[-1]

    assert client.request("DELETE", "/api/v1/auth/me", json={"confirm": True}).status_code == 200

    res = client.post(
        "/api/v1/auth/password/reset-confirm",
        json={"token": reset_tok, "new_password": "NewPassword123"},
    )
    assert res.status_code == 400
    assert res.json()["error"] == "invalid_token"


def test_verify_token_for_disabled_user_returns_invalid_token(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """T36: verify-email with a token whose user was disabled -> 400 invalid_token."""
    client, testing_session, email_sender, app = auth_test_env
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Disabled", "email": "disabled@example.com", "password": "Password123"},
    )
    assert reg.status_code == 201
    target_id = reg.json()["user"]["id"]
    _, verify_tok = email_sender.verification_tokens[-1]

    _seed_admin(testing_session)
    admin_client = TestClient(app)
    assert (
        admin_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123"},
        ).status_code
        == 200
    )
    assert admin_client.post(f"/api/v1/auth/users/{target_id}/disable").status_code == 200

    res = client.post("/api/v1/auth/verify-email", json={"token": verify_tok})
    assert res.status_code == 400
    assert res.json()["error"] == "invalid_token"


def test_register_rate_limit_returns_429_after_fifty_attempts(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """m-T02: the 51st register attempt for one email in the window is 429."""
    client, _testing_session, _email_sender, _app = auth_test_env
    statuses: list[int] = []
    for _ in range(51):
        res = client.post(
            "/api/v1/auth/register",
            json={"name": "Ratelimited", "email": "rl@example.com", "password": "Password123"},
        )
        statuses.append(res.status_code)
    assert statuses[0] == 201
    assert statuses[49] in (201, 409)
    assert statuses[50] == 429
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"name": "Ratelimited", "email": "rl@example.com", "password": "Password123"},
        ).json()["error"]
        == "rate_limited"
    )


def test_logout_without_a_session_token_is_401(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """m-T02: logout with no session cookie is 401, and a second logout after logout is 401."""
    client, _testing_session, _email_sender, app = auth_test_env
    fresh = TestClient(app)
    assert fresh.post("/api/v1/auth/logout").status_code == 401

    _register_and_login(client, name="Logout User", email="logout@example.com")
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 401


def test_reset_confirm_rate_limit_returns_429_after_twenty_attempts(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """m-T02: the 21st reset-confirm attempt for one token in the window is 429."""
    client, _testing_session, _email_sender, _app = auth_test_env
    statuses: list[int] = []
    for _ in range(21):
        res = client.post(
            "/api/v1/auth/password/reset-confirm",
            json={"token": "bogus-token-not-real", "new_password": "NewPassword123"},
        )
        statuses.append(res.status_code)
    assert statuses[:20] == [400] * 20
    assert statuses[20] == 429


def test_verify_email_rate_limit_returns_429_after_twenty_attempts(
    auth_test_env: tuple[TestClient, sessionmaker[Session], RecordingEmailSender, FastAPI],
) -> None:
    """m-T02: the 21st verify-email attempt for one token in the window is 429."""
    client, _testing_session, _email_sender, _app = auth_test_env
    statuses: list[int] = []
    for _ in range(21):
        res = client.post("/api/v1/auth/verify-email", json={"token": "bogus-token-not-real"})
        statuses.append(res.status_code)
    assert statuses[:20] == [400] * 20
    assert statuses[20] == 429
