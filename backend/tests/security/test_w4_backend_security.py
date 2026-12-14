"""W4 backend security fixes: compute rate limits, input bounds, body cap,
Treasury XML entities, email canonicalization, auth timing, CSRF Origin
guard, unhandled-exception logging, Dependabot config.

No real network or LLM: HTTP tests run on an Alembic-migrated SQLite DB
with the session dependency overridden.
"""

import logging
from collections.abc import Generator, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.core.config import settings
from app.core.db import get_db
from app.core.security import (
    RateLimitExceededError,
    check_compute_rate_limit,
    reset_compute_rate_limiters,
)
from app.main import create_app
from app.modules.m1_acquisition.adapters.treasury_macro_source import _parse_xml_entries
from app.modules.m5_peers.schemas import PeerComparisonRequest
from app.modules.m11_accounts import repository
from app.modules.m11_accounts.domain import auth_service
from app.modules.m11_accounts.domain.auth_service import (
    AuthDomainError,
    login_user,
    register_user,
)
from app.modules.m11_accounts.domain.email_address import normalize_email
from app.modules.m11_accounts.domain.password_hasher import hash_password, verify_password
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent

FULLWIDTH_EMAIL = "ｕｓｅｒ＠ｅｘａｍｐｌｅ．ｃｏｍ"  # user@example.com in fullwidth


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
def w4_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session (same pattern as the M11 service tests)."""
    db_url = f"sqlite:///{tmp_path / 'w4.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        yield db
    engine.dispose()


@pytest.fixture
def w4_client(w4_db: Session) -> Generator[TestClient, None, None]:
    """TestClient on the migrated SQLite DB, compute limiters reset around it."""
    reset_compute_rate_limiters()
    app = create_app()

    def override_get_db() -> Iterator[Session]:
        yield w4_db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app, raise_server_exceptions=False)
    reset_compute_rate_limiters()


# --- 1. Expensive compute endpoints are per-IP rate limited -------------------


def test_compute_rate_limiter_blocks_after_configured_max() -> None:
    """validation_all allows its configured 10/min per IP, then raises 429."""
    reset_compute_rate_limiters()
    try:
        for _ in range(10):
            check_compute_rate_limit("validation_all", "203.0.113.7", default_max_requests=10)
        with pytest.raises(RateLimitExceededError) as exc_info:
            check_compute_rate_limit("validation_all", "203.0.113.7", default_max_requests=10)
        assert exc_info.value.code == "rate_limited"
        assert exc_info.value.status_code == 429
        # A different IP has its own bucket.
        check_compute_rate_limit("validation_all", "203.0.113.8", default_max_requests=10)
    finally:
        reset_compute_rate_limiters()


def test_peers_endpoint_returns_standard_429_after_limit(
    w4_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The peers compute endpoint is wired to the limiter (429 standard shape)."""
    monkeypatch.setattr(
        "app.core.security.rate_limit_from_config",
        lambda section, **kwargs: (2, 60.0),
    )
    reset_compute_rate_limiters()
    url = "/api/v1/peers/companies/no-such-company"
    first = w4_client.post(url, json={"peer_company_ids": []})
    second = w4_client.post(url, json={"peer_company_ids": []})
    third = w4_client.post(url, json={"peer_company_ids": []})
    assert first.status_code != 429
    assert second.status_code != 429
    assert third.status_code == 429
    body = third.json()
    assert body["error"] == "rate_limited"
    assert body["message_ur"]
    assert body["request_id"] == third.headers["X-Request-Id"]


# --- 2. Input bounds ----------------------------------------------------------


def test_peer_comparison_request_forbids_extra_and_caps_list() -> None:
    """Extra fields, >50 peers, and over-long ids are all rejected."""
    assert PeerComparisonRequest(peer_company_ids=["sec:1"]).peer_company_ids == ["sec:1"]
    with pytest.raises(ValidationError):
        PeerComparisonRequest.model_validate({"peer_company_ids": [], "admin": True})
    with pytest.raises(ValidationError):
        PeerComparisonRequest(peer_company_ids=[f"sec:{i}" for i in range(51)])
    with pytest.raises(ValidationError):
        PeerComparisonRequest(peer_company_ids=["x" * 129])


def test_statement_and_evidence_strings_are_bounded() -> None:
    """Nested verify strings have generous caps; legit sizes still pass."""
    ok = ExplanationStatement(kind="plain", text="Revenue grew.")
    assert ok.text == "Revenue grew."
    with pytest.raises(ValidationError):
        ExplanationStatement(kind="plain", text="x" * 10_001)
    with pytest.raises(ValidationError):
        ExplanationStatement(kind="plain", text="ok", finding_id="x" * 257)

    base = {
        "source": "SEC EDGAR",
        "filing_or_field": "10-K",
        "formula": "provider value",
        "inputs": {"revenue": "1000"},
        "timestamp": datetime(2026, 12, 1, tzinfo=UTC),
        "version": "1",
        "result": "1000",
        "output_label": "provider_retrieved",
    }
    assert Evidence.model_validate(base).result == "1000"
    with pytest.raises(ValidationError):
        Evidence.model_validate({**base, "result": "x" * 10_001})
    with pytest.raises(ValidationError):
        Evidence.model_validate({**base, "inputs": {f"k{i}": "v" for i in range(257)}})
    with pytest.raises(ValidationError):
        Evidence.model_validate({**base, "inputs": {"k": "x" * 10_001}})


def test_oversized_body_returns_standard_413(w4_client: TestClient) -> None:
    """A >1 MiB JSON body is rejected before the handler, standard shape."""
    response = w4_client.post(
        "/api/v1/auth/login",
        content=b"x" * 1_100_000,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    body = response.json()
    assert body["error"] == "payload_too_large"
    assert body["message_ur"]
    assert body["request_id"] == response.headers["X-Request-Id"]


def test_chunked_oversized_body_without_content_length_is_413(
    w4_client: TestClient,
) -> None:
    """Chunked bodies are byte-counted too, not just Content-Length checked."""

    def chunks() -> Iterator[bytes]:
        for _ in range(12):
            yield b"x" * 100_000

    response = w4_client.post(
        "/api/v1/auth/login",
        content=chunks(),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["error"] == "payload_too_large"


def test_voice_endpoint_keeps_higher_body_cap(w4_client: TestClient) -> None:
    """Base64 voice bodies above 1 MiB reach the handler (401, not 413)."""
    response = w4_client.post(
        "/api/v1/assistant/transcribe",
        content=b"x" * 1_100_000,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code != 413


# --- 3. Treasury XML entity rejection -----------------------------------------

_VALID_XML = (
    b"<feed><entry><NEW_DATE>2026-12-01</NEW_DATE>"
    b"<BC_2YEAR>4.10</BC_2YEAR><BC_10YEAR>4.40</BC_10YEAR></entry></feed>"
)


def test_treasury_xml_doctype_entity_payload_rejected() -> None:
    """DOCTYPE/ENTITY payloads parse to no entries, even with a valid entry."""
    assert len(_parse_xml_entries(_VALID_XML)) == 1
    entity_payload = b'<?xml version="1.0"?><!DOCTYPE feed [<!ENTITY xxe "boom">]>' + _VALID_XML
    assert _parse_xml_entries(entity_payload) == []
    # UTF-16 encoding cannot smuggle the declaration past the check.
    assert _parse_xml_entries(entity_payload.decode("utf-8").encode("utf-16")) == []


# --- 4. Email canonicalization -------------------------------------------------


def test_normalize_email_folds_fullwidth_and_case() -> None:
    """Fullwidth and upper-case spellings canonicalize to the plain form."""
    assert normalize_email(FULLWIDTH_EMAIL) == "user@example.com"
    assert normalize_email("  USER@Example.COM ") == "user@example.com"


def test_rate_limit_buckets_collide_for_fullwidth_variant() -> None:
    """A fullwidth spelling shares the plain spelling's login bucket."""
    limiter = AuthRateLimiter(
        AuthLimitsConfig(
            login_max_requests=1,
            login_window_seconds=900.0,
            lockout_max_failed_attempts=5,
            lockout_minutes=15,
            reset_max_requests=1,
            reset_window_seconds=3600.0,
        )
    )
    assert limiter.allow_login("1.2.3.4", "user@example.com") is True
    assert limiter.allow_login("1.2.3.4", FULLWIDTH_EMAIL) is False
    assert limiter.allow_register("1.2.3.4", "user@example.com") is True
    assert limiter.allow_register("1.2.3.4", FULLWIDTH_EMAIL) is False


def test_register_fullwidth_variant_collides_with_existing_account(
    w4_db: Session,
) -> None:
    """Registering a fullwidth variant of an existing email is email_exists,
    and logging in with the variant reaches the same account."""
    sender = RecordingEmailSender()
    register_user(
        w4_db,
        name="User",
        email="user@example.com",
        password="Password123",
        email_sender=sender,
    )
    with pytest.raises(AuthDomainError) as exc_info:
        register_user(
            w4_db,
            name="Copy",
            email=FULLWIDTH_EMAIL,
            password="Password123",
            email_sender=sender,
        )
    assert exc_info.value.code == "email_exists"
    user, _token = login_user(
        w4_db,
        email=FULLWIDTH_EMAIL,
        password="Password123",
        client_ip="1.2.3.4",
        rate_limiter=AuthRateLimiter(),
    )
    assert user.email == "user@example.com"


# --- 6. Auth timing: dummy Argon2 work ----------------------------------------


def test_register_existing_email_does_dummy_hash(
    w4_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The existing-email register path still pays one Argon2 hash."""
    sender = RecordingEmailSender()
    register_user(
        w4_db,
        name="User",
        email="user@example.com",
        password="Password123",
        email_sender=sender,
    )
    calls: list[str] = []

    def counting_hash(password: str) -> str:
        calls.append(password)
        return hash_password(password)

    monkeypatch.setattr("app.modules.m11_accounts.domain.auth_service.hash_password", counting_hash)
    with pytest.raises(AuthDomainError) as exc_info:
        register_user(
            w4_db,
            name="Copy",
            email="user@example.com",
            password="Password123",
            email_sender=sender,
        )
    assert exc_info.value.code == "email_exists"
    assert len(calls) == 1


def test_disabled_and_locked_login_do_dummy_verify(
    w4_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Disabled and locked logins pay one verify before the same 401."""
    row = repository.create_user(
        w4_db,
        name="User",
        email="user@example.com",
        password_hash=hash_password("Password123"),
        role="User",
    )
    w4_db.commit()
    calls: list[str] = []

    def counting_verify(password: str, password_hash: str) -> bool:
        calls.append(password_hash)
        return verify_password(password, password_hash)

    monkeypatch.setattr(
        "app.modules.m11_accounts.domain.auth_service.verify_password", counting_verify
    )
    limiter = AuthRateLimiter()

    row.is_active = False
    w4_db.commit()
    with pytest.raises(AuthDomainError) as disabled:
        login_user(
            w4_db,
            email="user@example.com",
            password="Password123",
            client_ip="1.2.3.4",
            rate_limiter=limiter,
        )
    assert disabled.value.code == "invalid_credentials"
    assert len(calls) == 1
    assert calls[0] == auth_service._DUMMY_PASSWORD_HASH

    row.is_active = True
    row.locked_until = datetime.now(UTC) + timedelta(minutes=10)
    w4_db.commit()
    with pytest.raises(AuthDomainError) as locked:
        login_user(
            w4_db,
            email="user@example.com",
            password="Password123",
            client_ip="1.2.3.4",
            rate_limiter=limiter,
        )
    assert locked.value.code == "invalid_credentials"
    assert len(calls) == 2
    assert calls[1] == auth_service._DUMMY_PASSWORD_HASH


# --- 5. Unhandled exception logging --------------------------------------------


def test_unhandled_exception_is_logged_with_request_id() -> None:
    """A 500 logs the exception + request ID server-side; client stays generic."""
    app = create_app()

    @app.get("/api/v1/w4-boom")
    def boom() -> dict[str, str]:
        raise RuntimeError("secret-db-password-leak")

    # Own handler on the app.main logger: create_app() reconfigures the
    # root handlers, which would drop pytest's caplog handler.
    records: list[logging.LogRecord] = []

    class _Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    main_logger = logging.getLogger("app.main")
    handler = _Capture(level=logging.ERROR)
    main_logger.addHandler(handler)
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/api/v1/w4-boom")
    finally:
        main_logger.removeHandler(handler)
    assert response.status_code == 500
    assert response.json()["error"] == "internal_error"
    assert "secret-db-password-leak" not in response.text
    rid = response.headers["X-Request-Id"]
    assert records, "unhandled exception was not logged"
    assert any(rid in r.getMessage() for r in records)
    assert any(r.exc_info and r.exc_info[0] is RuntimeError for r in records)


# --- 7. CSRF Origin guard -------------------------------------------------------


def test_cross_site_cookie_post_is_rejected(w4_client: TestClient) -> None:
    """State-changing cookie request with a foreign Origin -> 403 standard shape."""
    response = w4_client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "https://evil.example"},
        cookies={settings.auth_cookie_name: "some-token"},
    )
    assert response.status_code == 403
    body = response.json()
    assert body["error"] == "forbidden"
    assert body["message_ur"]
    assert body["request_id"] == response.headers["X-Request-Id"]


def test_same_origin_and_no_origin_cookie_posts_are_allowed(
    w4_client: TestClient,
) -> None:
    """Matching Origin and absent Origin (non-browser) reach the handler."""
    same_origin = w4_client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "http://testserver"},
        cookies={settings.auth_cookie_name: "some-token"},
    )
    assert same_origin.status_code == 401  # handler ran; session is invalid
    no_origin = w4_client.post(
        "/api/v1/auth/logout",
        cookies={settings.auth_cookie_name: "some-token"},
    )
    assert no_origin.status_code == 401


def test_foreign_origin_without_cookie_or_on_get_is_not_csrf_blocked(
    w4_client: TestClient,
) -> None:
    """No session cookie = not cookie-auth; GET is not state-changing."""
    no_cookie = w4_client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "https://evil.example"},
    )
    assert no_cookie.status_code == 401
    get_response = w4_client.get(
        "/health",
        headers={"Origin": "https://evil.example"},
        cookies={settings.auth_cookie_name: "some-token"},
    )
    assert get_response.status_code == 200


# --- 8. Dependabot ---------------------------------------------------------------


def test_dependabot_covers_pip_npm_and_actions_weekly() -> None:
    """Dependabot config exists with weekly pip, npm, and actions updates."""
    config = yaml.safe_load((REPO_ROOT / ".github" / "dependabot.yml").read_text())
    assert config["version"] == 2
    updates = {entry["package-ecosystem"]: entry for entry in config["updates"]}
    assert set(updates) == {"pip", "npm", "github-actions"}
    for entry in updates.values():
        assert entry["schedule"]["interval"] == "weekly"
    assert updates["pip"]["directory"] == "/backend"
