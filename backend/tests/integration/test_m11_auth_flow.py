"""Integration tests for M11 (FR-19.1 to FR-19.11) using Alembic-migrated SQLite DB."""

from collections.abc import Generator
from pathlib import Path
from typing import Annotated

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
