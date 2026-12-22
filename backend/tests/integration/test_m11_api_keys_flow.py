"""Integration tests for per-user API keys (FR-22.4, FR-23; issue D59).

Covers issue (plaintext once, hash-only storage), list (metadata only),
revoke (own key, idempotent), ownership (another user's key is 404 and
never listed), header verification (X-API-Key and Bearer, never URL),
revoked/unknown/disabled rejection, audit rows, and the reversible
0010 migration. Uses an Alembic-migrated SQLite DB like the M11 auth
flow tests.
"""

import logging
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.core.security import hash_api_key, reset_compute_rate_limiters
from app.main import create_app
from app.modules.m11_accounts.api import get_auth_rate_limiter, get_email_sender
from app.modules.m11_accounts.domain.password_hasher import hash_password
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from app.modules.m11_accounts.models import ApiKeyRow, LoginAuditRow

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


class _SilentEmailSender:
    def send_verification_email(self, to_email: str, token: str) -> None:
        pass

    def send_password_reset_email(self, to_email: str, token: str) -> None:
        pass


@pytest.fixture
def api_key_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session], FastAPI], None, None]:
    """Alembic-migrated SQLite DB + TestClient, rate limiters reset."""
    db_url = f"sqlite:///{tmp_path / 'api_keys.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_email_sender] = lambda: _SilentEmailSender()
    app.dependency_overrides[get_auth_rate_limiter] = lambda: AuthRateLimiter(
        AuthLimitsConfig(
            login_max_requests=50,
            login_window_seconds=900.0,
            lockout_max_failed_attempts=5,
            lockout_minutes=15,
            reset_max_requests=20,
            reset_window_seconds=3600.0,
        )
    )
    reset_compute_rate_limiters()
    with TestClient(app) as client:
        yield client, testing_session, app
    reset_compute_rate_limiters()
    engine.dispose()


def _register_and_login(client: TestClient, email: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Key User", "email": email, "password": "Password123"},
    )
    assert reg.status_code == 201
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123"})
    assert login.status_code == 200
    return str(reg.json()["user"]["id"])


def _create_key(client: TestClient, name: str = "laptop") -> tuple[str, str]:
    res = client.post("/api/v1/auth/api-keys", json={"name": name})
    assert res.status_code == 201, res.text
    body = res.json()
    return str(body["api_key"]), str(body["key"]["id"])


def test_create_list_verify_revoke_lifecycle(
    api_key_env: tuple[TestClient, sessionmaker[Session], FastAPI],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, testing_session, _app = api_key_env
    user_id = _register_and_login(client, "owner@example.com")

    with caplog.at_level(logging.DEBUG):
        created = client.post("/api/v1/auth/api-keys", json={"name": "laptop"})
    assert created.status_code == 201
    body = created.json()
    raw_key = body["api_key"]
    key_id = body["key"]["id"]
    assert raw_key.startswith("sft_")
    assert body["key"]["name"] == "laptop"
    assert body["key"]["key_prefix"] == raw_key[:12]
    assert body["key"]["revoked_at"] is None
    assert body["message"] and body["message_ur"]
    # Plaintext is never logged.
    assert raw_key not in caplog.text

    # Hash-only storage: the row holds the SHA-256, never the plaintext.
    with testing_session() as db:
        row = db.get(ApiKeyRow, key_id)
        assert row is not None
        assert row.key_hash == hash_api_key(raw_key)
        assert raw_key not in (row.key_hash, row.key_prefix, row.name)

    # List shows metadata only: no plaintext, no hash.
    listed = client.get("/api/v1/auth/api-keys")
    assert listed.status_code == 200
    keys = listed.json()["keys"]
    assert [key["id"] for key in keys] == [key_id]
    assert raw_key not in listed.text
    assert hash_api_key(raw_key) not in listed.text

    # Header verification works via X-API-Key and via Bearer, with no
    # session cookie needed (fresh client).
    fresh = TestClient(_app)
    by_header = fresh.get("/api/v1/auth/api-keys/verify", headers={"X-API-Key": raw_key})
    assert by_header.status_code == 200
    assert by_header.json()["user"]["id"] == user_id
    by_bearer = fresh.get(
        "/api/v1/auth/api-keys/verify",
        headers={"Authorization": f"Bearer {raw_key}"},
    )
    assert by_bearer.status_code == 200

    # A key in the URL is never accepted (header only).
    by_url = fresh.get("/api/v1/auth/api-keys/verify", params={"api_key": raw_key})
    assert by_url.status_code == 401
    assert by_url.json()["error"] == "invalid_api_key"
    assert by_url.json()["message_ur"]

    # Conflicting headers are rejected, not silently preferred.
    conflict = fresh.get(
        "/api/v1/auth/api-keys/verify",
        headers={"X-API-Key": raw_key, "Authorization": "Bearer sft_wrong"},
    )
    assert conflict.status_code == 401

    # Unknown and missing keys get the same standard error.
    for headers in ({}, {"X-API-Key": "sft_not-a-real-key"}):
        rejected = fresh.get("/api/v1/auth/api-keys/verify", headers=headers)
        assert rejected.status_code == 401
        assert rejected.json()["error"] == "invalid_api_key"
        assert rejected.json()["request_id"]

    # Revoke own key; the revoked key is then rejected by the dependency.
    revoked = client.delete(f"/api/v1/auth/api-keys/{key_id}")
    assert revoked.status_code == 200
    assert revoked.json()["message_ur"]
    after = fresh.get("/api/v1/auth/api-keys/verify", headers={"X-API-Key": raw_key})
    assert after.status_code == 401
    assert after.json()["error"] == "invalid_api_key"

    # Revoke is idempotent; list now shows revoked_at.
    assert client.delete(f"/api/v1/auth/api-keys/{key_id}").status_code == 200
    listed_after = client.get("/api/v1/auth/api-keys").json()["keys"]
    assert listed_after[0]["revoked_at"] is not None

    # Audit: exactly one create and one revoke row, no key material.
    with testing_session() as db:
        audits = list(
            db.scalars(
                select(LoginAuditRow).where(
                    LoginAuditRow.user_id == user_id,
                    LoginAuditRow.event.in_(["api_key_create", "api_key_revoke"]),
                )
            ).all()
        )
    assert sorted(audit.event for audit in audits) == ["api_key_create", "api_key_revoke"]
    assert all(audit.result == "success" for audit in audits)


def test_other_users_key_is_invisible_and_unrevocable(
    api_key_env: tuple[TestClient, sessionmaker[Session], FastAPI],
) -> None:
    client, _testing_session, app = api_key_env
    _register_and_login(client, "first@example.com")
    raw_key, key_id = _create_key(client)

    other = TestClient(app)
    _register_and_login(other, "second@example.com")
    assert other.get("/api/v1/auth/api-keys").json()["keys"] == []
    # Another user's key id is a 404, identical to an unknown id.
    assert other.delete(f"/api/v1/auth/api-keys/{key_id}").status_code == 404
    unknown = other.delete("/api/v1/auth/api-keys/00000000-0000-0000-0000-000000000000")
    assert unknown.status_code == 404
    assert unknown.json()["error"] == "not_found"

    # The first user's key still works: the failed revoke changed nothing.
    fresh = TestClient(app)
    assert (
        fresh.get("/api/v1/auth/api-keys/verify", headers={"X-API-Key": raw_key}).status_code == 200
    )


def test_api_key_endpoints_require_login_and_valid_name(
    api_key_env: tuple[TestClient, sessionmaker[Session], FastAPI],
) -> None:
    client, _testing_session, app = api_key_env
    guest = TestClient(app)
    assert guest.post("/api/v1/auth/api-keys", json={"name": "x"}).status_code == 401
    assert guest.get("/api/v1/auth/api-keys").status_code == 401
    assert guest.delete("/api/v1/auth/api-keys/some-id").status_code == 401

    _register_and_login(client, "named@example.com")
    assert client.post("/api/v1/auth/api-keys", json={"name": "  "}).status_code == 422
    assert client.post("/api/v1/auth/api-keys", json={}).status_code == 422
    assert (
        client.post("/api/v1/auth/api-keys", json={"name": "ok", "user_id": "spoof"}).status_code
        == 422
    )


def test_disabled_account_key_is_rejected_and_revoked(
    api_key_env: tuple[TestClient, sessionmaker[Session], FastAPI],
) -> None:
    client, testing_session, app = api_key_env
    target_id = _register_and_login(client, "victim@example.com")
    raw_key, key_id = _create_key(client)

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
    admin = TestClient(app)
    assert (
        admin.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123"},
        ).status_code
        == 200
    )
    assert admin.post(f"/api/v1/auth/users/{target_id}/disable").status_code == 200

    fresh = TestClient(app)
    rejected = fresh.get("/api/v1/auth/api-keys/verify", headers={"X-API-Key": raw_key})
    assert rejected.status_code == 401
    with testing_session() as db:
        row = db.get(ApiKeyRow, key_id)
        assert row is not None and row.revoked_at is not None


def test_account_deletion_removes_api_keys(
    api_key_env: tuple[TestClient, sessionmaker[Session], FastAPI],
) -> None:
    client, testing_session, app = api_key_env
    _register_and_login(client, "gone@example.com")
    raw_key, key_id = _create_key(client)
    assert client.request("DELETE", "/api/v1/auth/me", json={"confirm": True}).status_code == 200
    with testing_session() as db:
        assert db.get(ApiKeyRow, key_id) is None
    fresh = TestClient(app)
    assert (
        fresh.get("/api/v1/auth/api-keys/verify", headers={"X-API-Key": raw_key}).status_code == 401
    )


def test_migration_0010_is_reversible(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Upgrade creates api_keys; downgrade to 0009 drops it; re-upgrade restores."""
    db_url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    engine = create_engine(db_url)

    command.upgrade(cfg, "head")
    assert "api_keys" in inspect(engine).get_table_names()
    columns = {column["name"] for column in inspect(engine).get_columns("api_keys")}
    assert columns == {
        "id",
        "user_id",
        "name",
        "key_prefix",
        "key_hash",
        "created_at",
        "last_used_at",
        "revoked_at",
    }

    command.downgrade(cfg, "0009_threshold_distances")
    assert "api_keys" not in inspect(engine).get_table_names()
    assert "users" in inspect(engine).get_table_names()

    command.upgrade(cfg, "head")
    assert "api_keys" in inspect(engine).get_table_names()
    engine.dispose()
