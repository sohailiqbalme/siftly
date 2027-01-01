# m8_assistant — integration tests: standalone POST /assistant/ask with
# an optional company, login gate, history with a null company, Roman
# Urdu, and migration 0015 (FR-12, FR-17, FR-19).

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m11_accounts.api import get_auth_rate_limiter
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture
def standalone_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide an Alembic-migrated SQLite DB and TestClient (no companies seeded)."""
    db_file = tmp_path / "m8_standalone_integration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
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

    def override_get_db() -> Iterator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_auth_rate_limiter] = lambda: rate_limiter
    with TestClient(app) as client:
        yield client, testing_session
    engine.dispose()


def _register_and_login(client: TestClient, *, email: str) -> None:
    """Register and log in one TEST user."""
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "test-password-123"},
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "test-password-123"}
    )
    assert login.status_code == 200, login.text


def test_standalone_ask_requires_login(
    standalone_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Anonymous standalone ask is 401: history needs a logged-in user (FR-19)."""
    client, _ = standalone_env
    response = client.post("/api/v1/assistant/ask", json={"question": "What is net margin?"})
    assert response.status_code == 401, response.text


def test_standalone_definition_saved_to_history_without_company(
    standalone_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A no-company definition answers from the catalogue and saves null-company history."""
    client, _ = standalone_env
    _register_and_login(client, email="standalone-a@example.com")
    response = client.post("/api/v1/assistant/ask", json={"question": "What is net margin?"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert "Net income / Revenue" in body["answer"]["answer_text"]
    assert body["answer"]["cited_evidence"][0]["inputs"]["concept_id"] == "MET-005"
    assert body["history_id"]

    history = client.get("/api/v1/assistant/history")
    assert history.status_code == 200, history.text
    entries = history.json()
    assert len(entries) == 1
    assert entries[0]["company_id"] is None
    assert entries[0]["question"] == "What is net margin?"

    entry = client.get(f"/api/v1/assistant/history/{body['history_id']}")
    assert entry.status_code == 200, entry.text
    assert entry.json()["company_id"] is None


def test_standalone_company_specific_question_is_not_available(
    standalone_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A value question without a company never invents a figure."""
    client, _ = standalone_env
    _register_and_login(client, email="standalone-b@example.com")
    response = client.post("/api/v1/assistant/ask", json={"question": "What is the net margin?"})
    assert response.status_code == 200, response.text
    text_body = response.json()["answer"]["answer_text"]
    assert text_body.startswith("Not available without a selected company")
    assert "%" not in text_body


def test_standalone_roman_urdu_and_explicit_language(
    standalone_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Roman Urdu answers in Roman Urdu (stored ur); explicit en wins over script."""
    client, _ = standalone_env
    _register_and_login(client, email="standalone-c@example.com")
    roman = client.post("/api/v1/assistant/ask", json={"question": "net margin kya hai"})
    assert roman.status_code == 200, roman.text
    assert roman.json()["answer"]["language"] == "ur"
    assert "kitna bachta hai" in roman.json()["answer"]["answer_text"]

    explicit = client.post(
        "/api/v1/assistant/ask",
        json={"question": "net margin kya hai", "language": "en"},
    )
    assert explicit.status_code == 200, explicit.text
    assert explicit.json()["answer"]["language"] == "en"
    assert "left as profit" in explicit.json()["answer"]["answer_text"]


def test_standalone_with_company_id_routes_to_company_ask(
    standalone_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A company_id in the body is the company ask: unknown company is 404."""
    client, _ = standalone_env
    _register_and_login(client, email="standalone-d@example.com")
    response = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What is the net margin?", "company_id": "sec:0000000999"},
    )
    assert response.status_code == 404, response.text


def test_standalone_peers_without_company_is_validation_error(
    standalone_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Peer ids without a company are rejected, never silently ignored."""
    client, _ = standalone_env
    _register_and_login(client, email="standalone-e@example.com")
    response = client.post(
        "/api/v1/assistant/ask",
        json={"question": "Compare with peers", "peer_company_ids": ["sec:0000000002"]},
    )
    assert response.status_code == 422, response.text


def test_migration_0015_nullable_company_and_downgrade_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """0015 makes company_id nullable; downgrade refuses standalone rows."""
    db_file = tmp_path / "m8_0015_cycle.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    columns = {c["name"]: c for c in inspect(engine).get_columns("assistant_history")}
    assert columns["company_id"]["nullable"] is True

    # Clean downgrade/upgrade cycle with no standalone rows.
    command.downgrade(alembic_cfg, "0014_rm06_item_durations")
    columns = {c["name"]: c for c in inspect(engine).get_columns("assistant_history")}
    assert columns["company_id"]["nullable"] is False
    command.upgrade(alembic_cfg, "head")

    # A standalone row blocks the downgrade instead of inventing a company.
    with engine.begin() as connection:
        connection.execute(text("PRAGMA foreign_keys=OFF"))
        connection.execute(
            text(
                "INSERT INTO assistant_history "
                "(id, user_id, company_id, question, input_method, language, "
                "answer_json, created_at) VALUES "
                "('h-standalone', 'u-test', NULL, 'What is net margin?', "
                "'typed', 'en', '{}', '2026-12-31 00:00:00')"
            )
        )
    with pytest.raises(RuntimeError, match="refusing downgrade"):
        command.downgrade(alembic_cfg, "0014_rm06_item_durations")
    engine.dispose()
