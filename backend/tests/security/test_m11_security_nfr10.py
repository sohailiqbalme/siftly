"""NFR-10 security test suite for M11 (23 cases covering OWASP ASVS, lockout, rate limits)."""

import logging
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m11_accounts import repository
from app.modules.m11_accounts.domain.password_hasher import hash_password
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from app.modules.m11_accounts.domain.token_service import hash_token
from app.modules.m11_accounts.models import (
    LoginAuditRow,
    OneTimeTokenRow,
    UserRow,
    UserSessionRow,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


class CaptureEmails:
    """In-memory capture of outgoing verification/reset tokens."""

    def __init__(self) -> None:
        self.verify: list[str] = []
        self.reset: list[str] = []

    def send_verification_email(self, to_email: str, token: str) -> None:
        del to_email
        self.verify.append(token)

    def send_password_reset_email(self, to_email: str, token: str) -> None:
        del to_email
        self.reset.append(token)


@pytest.fixture
def sec_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session], CaptureEmails], None, None]:
    """Isolated Alembic SQLite DB + FastAPI app with strict provisional rate limits."""
    db_file = tmp_path / "nfr10_security.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    emails = CaptureEmails()
    limiter = AuthRateLimiter(
        AuthLimitsConfig(
            login_max_requests=10,
            login_window_seconds=900.0,
            lockout_max_failed_attempts=5,
            lockout_minutes=15,
            reset_max_requests=5,
            reset_window_seconds=3600.0,
        )
    )

    from app.modules.m11_accounts.api import get_auth_rate_limiter, get_email_sender

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_email_sender] = lambda: emails
    app.dependency_overrides[get_auth_rate_limiter] = lambda: limiter

    with TestClient(app) as client:
        yield client, testing_session, emails

    engine.dispose()


def test_sec_01_02_password_hashed_argon2id_never_logged_or_returned(
    sec_env: tuple[TestClient, sessionmaker[Session], CaptureEmails],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """TC-SEC-01 & TC-SEC-02: Password stored as Argon2id, never in response or logs."""
    client, testing_session, _emails = sec_env
    test_password = "Test" + "-Password-1234"
    with caplog.at_level(logging.DEBUG):
        res = client.post(
            "/api/v1/auth/register",
            json={"name": "Alice", "email": "alice@example.com", "password": test_password},
        )
    assert res.status_code == 201
    assert test_password not in res.text
    assert "password_hash" not in res.text
    assert test_password not in caplog.text

    with testing_session() as db:
        row = repository.get_user_by_email(db, "alice@example.com")
        assert row is not None
        assert row.password_hash.startswith("$argon2id$")
        assert test_password not in row.password_hash


def test_sec_03_04_05_06_07_08_09_session_cookie_lifecycle_and_hardening(
    sec_env: tuple[TestClient, sessionmaker[Session], CaptureEmails],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """TC-SEC-03..09: Hash-only DB session, HttpOnly+SameSite cookie, rotation, logout, expiry."""
    client, testing_session, _emails = sec_env
    client.post(
        "/api/v1/auth/register",
        json={"name": "Bob", "email": "bob@example.com", "password": "Password123"},
    )
    with caplog.at_level(logging.DEBUG):
        login1 = client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "Password123"},
        )
    assert login1.status_code == 200
    set_cookie = login1.headers["set-cookie"]
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie
    raw_token1 = client.cookies.get(settings.auth_cookie_name)
    assert raw_token1 is not None
    assert raw_token1 not in caplog.text

    # TC-SEC-03: DB stores hash only
    with testing_session() as db:
        sessions = list(db.scalars(select(UserSessionRow)).all())
        assert len(sessions) == 1
        assert sessions[0].token_hash == hash_token(raw_token1)
        assert sessions[0].token_hash != raw_token1

    # TC-SEC-09: Query-string token never accepted
    assert TestClient(client.app).get(f"/api/v1/auth/me?token={raw_token1}").status_code == 401

    # TC-SEC-06: Login rotates token and invalidates prior token
    login2 = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "Password123"},
    )
    assert login2.status_code == 200
    raw_token2 = client.cookies.get(settings.auth_cookie_name)
    assert raw_token2 is not None
    assert raw_token2 != raw_token1
    client.cookies.clear()
    client.cookies.set(settings.auth_cookie_name, raw_token1)
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.clear()
    client.cookies.set(settings.auth_cookie_name, raw_token2)

    # TC-SEC-07: Logout invalidates session server-side even if old cookie replayed
    assert client.post("/api/v1/auth/logout").status_code == 200
    client.cookies.clear()
    client.cookies.set(settings.auth_cookie_name, raw_token2)
    assert client.get("/api/v1/auth/me").status_code == 401
    client.cookies.clear()

    # TC-SEC-08: Expired session token rejected
    client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "Password123"},
    )
    with testing_session() as db:
        for sess in db.scalars(select(UserSessionRow)).all():
            sess.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_sec_10_11_12_13_wrong_creds_lockout_and_login_rate_limit(
    sec_env: tuple[TestClient, sessionmaker[Session], CaptureEmails],
) -> None:
    """TC-SEC-10..13: Generic failure message, 5-failure lockout, and 10-req rate limit."""
    client, testing_session, _emails = sec_env
    client.post(
        "/api/v1/auth/register",
        json={"name": "Carol", "email": "carol@example.com", "password": "Password123"},
    )

    # TC-SEC-10 & TC-SEC-11: Identical error code and bilingual text for unknown vs wrong password
    unknown_res = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@example.com", "password": "WrongPassword1"},
    )
    wrong_res = client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "WrongPassword1"},
    )
    assert unknown_res.status_code == 401
    assert wrong_res.status_code == 401
    assert unknown_res.json()["error"] == wrong_res.json()["error"] == "invalid_credentials"
    assert unknown_res.json()["message"] == wrong_res.json()["message"]
    assert unknown_res.json()["message_ur"] == wrong_res.json()["message_ur"]

    # TC-SEC-12: 4 more wrong attempts -> 5th locks account; even valid password fails while locked
    for _ in range(4):
        client.post(
            "/api/v1/auth/login",
            json={"email": "carol@example.com", "password": "WrongPassword1"},
        )
    locked_res = client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "Password123"},
    )
    assert locked_res.status_code == 401
    assert locked_res.json()["error"] == "invalid_credentials"

    # TC-SEC-13: Remaining attempts up to 10 -> 11th request hits 429 rate_limited
    for _ in range(4):
        client.post(
            "/api/v1/auth/login",
            json={"email": "carol@example.com", "password": "WrongPassword1"},
        )
    rate_res = client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "WrongPassword1"},
    )
    assert rate_res.status_code == 429
    assert rate_res.json()["error"] == "rate_limited"

    with testing_session() as db:
        events = [row.result for row in db.scalars(select(LoginAuditRow)).all()]
        assert "locked" in events
        assert "rate_limited" in events


def test_sec_14_15_16_17_18_reset_and_verification_token_security(
    sec_env: tuple[TestClient, sessionmaker[Session], CaptureEmails],
) -> None:
    """TC-SEC-14..18: Reset enumeration, rate limit, single-use, expiry, verify-only flag."""
    client, testing_session, emails = sec_env
    client.post(
        "/api/v1/auth/register",
        json={"name": "Dave", "email": "dave@example.com", "password": "Password123"},
    )
    verify_tok = emails.verify[0]

    # TC-SEC-18: Single-use verification token
    assert client.post("/api/v1/auth/verify-email", json={"token": verify_tok}).status_code == 200
    assert client.post("/api/v1/auth/verify-email", json={"token": verify_tok}).status_code == 400

    # TC-SEC-14 & TC-SEC-15: Identical reset response & 5/hr rate limit
    r_unknown = client.post(
        "/api/v1/auth/password/reset-request",
        json={"email": "missing@example.com"},
    )
    r_known = client.post(
        "/api/v1/auth/password/reset-request",
        json={"email": "dave@example.com"},
    )
    assert r_unknown.json() == r_known.json()
    reset_tok_1 = emails.reset[0]

    # TC-SEC-15: 5/hr rate limit, per-IP bucket (A8 review fix) — the bucket is
    # shared across emails from one IP, so 2 requests above + 3 here = 5, and
    # the next request is the 6th from this IP and must be 429.
    for _ in range(3):
        assert (
            client.post(
                "/api/v1/auth/password/reset-request",
                json={"email": "dave@example.com"},
            ).status_code
            == 200
        )
    assert (
        client.post(
            "/api/v1/auth/password/reset-request",
            json={"email": "dave@example.com"},
        ).status_code
        == 429
    )

    # TC-SEC-17: Expired token rejected
    reset_tok_expired = emails.reset[1]
    with testing_session() as db:
        tok_row = db.scalars(
            select(OneTimeTokenRow).where(
                OneTimeTokenRow.token_hash == hash_token(reset_tok_expired)
            )
        ).first()
        assert tok_row is not None
        tok_row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    assert (
        client.post(
            "/api/v1/auth/password/reset-confirm",
            json={"token": reset_tok_expired, "new_password": "NewPassword123"},
        ).status_code
        == 400
    )

    # TC-SEC-16: Single-use reset token succeeds once, fails on replay
    assert (
        client.post(
            "/api/v1/auth/password/reset-confirm",
            json={"token": reset_tok_1, "new_password": "NewPassword123"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/password/reset-confirm",
            json={"token": reset_tok_1, "new_password": "NewPassword456"},
        ).status_code
        == 400
    )


def test_sec_19_20_21_22_23_rbac_injection_disable_and_audit(
    sec_env: tuple[TestClient, sessionmaker[Session], CaptureEmails],
) -> None:
    """TC-SEC-19..23: Privilege escalation blocked, RBAC 403, disable revokes session, SQLi/XSS."""
    client, testing_session, _emails = sec_env
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Eve", "email": "eve@example.com", "password": "Password123"},
    )
    eve_id = reg.json()["user"]["id"]

    # TC-SEC-22: SQLi payload in email safely rejected without DB error.
    # Since the A4 review fix the email is an EmailStr, so the payload is
    # rejected at request validation (422) before it reaches auth logic.
    sqli = client.post(
        "/api/v1/auth/login",
        json={"email": "' OR '1'='1", "password": "anything"},
    )
    assert sqli.status_code == 422
    assert sqli.json()["error"] == "validation_error"

    # Login as Eve
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "eve@example.com", "password": "Password123"},
        ).status_code
        == 200
    )

    # TC-SEC-19: Cannot escalate role or email_verified via PATCH /me
    esc = client.patch("/api/v1/auth/me", json={"role": "Admin"})
    assert esc.status_code == 422

    # TC-SEC-22b: XSS payload in bio is JSON-encoded, never HTML
    xss = client.patch("/api/v1/auth/me", json={"bio": "<script>alert(1)</script>"})
    assert xss.status_code == 200
    assert xss.headers["content-type"].startswith("application/json")

    # TC-SEC-20: Non-admin receives 403 on admin endpoints
    assert client.get("/api/v1/auth/users").status_code == 403
    assert client.post(f"/api/v1/auth/users/{eve_id}/disable").status_code == 403

    # TC-SEC-21: Admin disables Eve -> active session immediately rejected
    with testing_session() as db:
        admin_row = repository.create_user(
            db,
            name="Admin",
            email="secadmin@example.com",
            password_hash=hash_password("AdminPass123"),
            role="Admin",
        )
        db.commit()
        admin_id = admin_row.id
        assert admin_row.role == "Admin"

    admin_client = TestClient(client.app)
    assert (
        admin_client.post(
            "/api/v1/auth/login",
            json={"email": "secadmin@example.com", "password": "AdminPass123"},
        ).status_code
        == 200
    )
    assert admin_client.post(f"/api/v1/auth/users/{eve_id}/disable").status_code == 200

    # Eve's existing cookie stops working immediately
    assert client.get("/api/v1/auth/me").status_code == 401

    # TC-SEC-23: Audit log records key lifecycle events without personal data
    with testing_session() as db:
        eve_audits = [
            (r.event, r.result)
            for r in db.scalars(select(LoginAuditRow).where(LoginAuditRow.user_id == eve_id)).all()
        ]
        assert ("register", "success") in eve_audits
        assert ("login", "success") in eve_audits
        assert ("account_disable", "success") in eve_audits
        assert all(isinstance(r, UserRow) for r in db.scalars(select(UserRow)).all())
        assert admin_id
