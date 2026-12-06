"""Placeholder invariant tests and active M11 login-gate invariant."""

from collections.abc import Generator
from pathlib import Path
from typing import Annotated

import pytest
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.auth import User
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m11_accounts.api import require_current_user

pytestmark = pytest.mark.invariant

BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.mark.skip(reason="M7 not built yet: claim verifier blocks LLM numbers with no Evidence")
def test_llm_number_without_evidence_is_blocked() -> None:
    """An LLM number with no Evidence record is blocked (M7)."""
    raise AssertionError("placeholder only")


@pytest.mark.skip(reason="M4 not built yet: risk rules must return their evidence")
def test_every_risk_rule_returns_its_evidence() -> None:
    """Every risk rule returns its evidence (M4)."""
    raise AssertionError("placeholder only")


@pytest.mark.skip(reason="M3 not built yet: metrics with missing inputs")
def test_metric_with_missing_input_returns_not_available() -> None:
    """A metric with missing input returns 'not available', never a guess (M3)."""
    raise AssertionError("placeholder only")


def test_saved_analysis_without_login_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A saved analysis or assistant history request without login is rejected (M11, FR-19.9)."""
    db_file = tmp_path / "m11_invariant.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = create_app()

    @app.get("/api/v1/analyses/saved")
    def saved_analysis_gate(
        user: Annotated[User, Depends(require_current_user)],
    ) -> dict[str, str]:
        return {"owner": user.id}

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db

    with TestClient(app) as client:
        unauth = client.get("/api/v1/analyses/saved")
        assert unauth.status_code == 401
        assert unauth.json()["error"] == "unauthorized"
        assert unauth.json()["message_ur"]

        # Register + login passes the login gate, then logout rejects again.
        assert (
            client.post(
                "/api/v1/auth/register",
                json={"name": "Sohail", "email": "sohail@example.com", "password": "Password123"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "sohail@example.com", "password": "Password123"},
            ).status_code
            == 200
        )
        assert client.get("/api/v1/analyses/saved").status_code == 200
        assert client.post("/api/v1/auth/logout").status_code == 200
        assert client.get("/api/v1/analyses/saved").status_code == 401

    engine.dispose()


@pytest.mark.skip(reason="M5 not built yet: peer comparison never ranks")
def test_peer_comparison_never_returns_a_ranking() -> None:
    """A peer comparison never returns a ranking or a 'best company' (M5)."""
    raise AssertionError("placeholder only")
