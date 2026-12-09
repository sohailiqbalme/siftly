# m10_evaluation — the shared seeded environment for every NFR measurement.
#
# One file, one job: provide an Alembic-migrated SQLite database, a
# TestClient, the six seeded golden companies and one logged-in test user.
# Every measurement in this folder runs against this environment, so the
# numbers are comparable and reproducible.

from collections.abc import Generator, Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.auth import User
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m11_accounts.api import get_auth_rate_limiter
from app.modules.m11_accounts.domain.rate_limiter import (
    AuthLimitsConfig,
    AuthRateLimiter,
)
from tests.evaluation.golden_seeding import QUESTION_COMPANIES, seed_evaluation_companies

BACKEND_DIR = Path(__file__).resolve().parents[2]

# The test user for the assistant and timing measurements (a TEST account,
# never a real person).
EVAL_USER_EMAIL = "eval-user@example.com"
EVAL_USER_PASSWORD = "Eval-Password-1234"


class EvaluationEnv:
    """One seeded environment: client, session factory, companies, user."""

    def __init__(
        self,
        client: TestClient,
        session_factory: sessionmaker[Session],
        company_ids: dict[str, str],
        user: User,
    ) -> None:
        self.client = client
        self.session_factory = session_factory
        self.company_ids = company_ids
        self.user = user

    def company_id(self, ticker: str) -> str:
        """The canonical id of a seeded company, by fixture ticker."""
        return self.company_ids[ticker]


@pytest.fixture
def eval_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[EvaluationEnv, None, None]:
    """Provide the seeded evaluation environment (DB + client + user)."""
    db_file = tmp_path / "m10_evaluation.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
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

    def _override_db() -> Iterator[Session]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_auth_rate_limiter] = lambda: rate_limiter

    with TestClient(app) as client:
        with testing_session() as db:
            company_ids = seed_evaluation_companies(db, QUESTION_COMPANIES)
        registered = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Evaluation User",
                "email": EVAL_USER_EMAIL,
                "password": EVAL_USER_PASSWORD,
            },
        )
        assert registered.status_code == 201, registered.text
        user = User(**registered.json()["user"])
        logged_in = client.post(
            "/api/v1/auth/login",
            json={"email": EVAL_USER_EMAIL, "password": EVAL_USER_PASSWORD},
        )
        assert logged_in.status_code == 200, logged_in.text
        yield EvaluationEnv(client, testing_session, company_ids, user)
    engine.dispose()
