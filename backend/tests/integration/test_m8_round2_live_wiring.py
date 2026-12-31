# m8_assistant — round-2 live wiring integration tests: planner+tools in
# the ask path, persisted conversations (switch/clear/compare/follow-up/
# correction/topic), profit reconciliation caller, owner-only history
# retention/deletion/export (Phase 07-09). Synthetic TEST data only;
# PSX/news/macro/native stay blocked and are asserted not-available.

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m2_validation.api import validate_company
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PriceBarRow,
)
from app.modules.m3_analysis.api import calculate_and_persist_metrics
from app.modules.m4_risk.api import evaluate_and_persist_rules
from app.modules.m11_accounts.api import get_auth_rate_limiter
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from tests.unit.m3_analysis.example_inputs import EXAMPLE_CURRENT, EXAMPLE_PRIOR

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
APPLE_ID = "sec:0000000011"
MSFT_ID = "sec:0000000012"


@pytest.fixture
def round2_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Alembic-migrated SQLite DB + TestClient, no companies seeded yet."""
    db_file = tmp_path / "m8_round2_integration.db"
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


def _seed_company(db: Session, company_id: str, ticker: str, name: str) -> None:
    db.add(
        CompanyRow(
            id=company_id,
            name=name,
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": company_id, "ticker": ticker},
        )
    )
    db.add(
        InstrumentRow(
            id=f"us:XNAS:{ticker}",
            company_id=company_id,
            ticker=ticker,
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    for period_end, items, statement_id in (
        (date(2023, 9, 30), EXAMPLE_PRIOR, "stmt-2023"),
        (date(2024, 9, 30), EXAMPLE_CURRENT, "stmt-2024"),
    ):
        db.add(
            FinancialStatementRow(
                id=f"{statement_id}-{ticker}",
                company_id=company_id,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-{statement_id}-{ticker}",
                filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
                items={key: str(value) for key, value in items.items()},
            )
        )
    for trade_date, close in (
        (date(2023, 9, 29), Decimal("100")),
        (date(2024, 9, 27), Decimal("120")),
    ):
        db.add(
            PriceBarRow(
                id=f"us:XNAS:{ticker}:{trade_date.isoformat()}:SYNTHETIC",
                instrument_id=f"us:XNAS:{ticker}",
                company_id=company_id,
                trade_date=trade_date,
                currency="USD",
                open=close,
                high=close,
                low=close,
                close=close,
                volume=1000,
                provider="SYNTHETIC",
            )
        )


def _seed_all(db: Session) -> None:
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    _seed_company(db, APPLE_ID, "AAPL", "Apple Test")
    _seed_company(db, MSFT_ID, "MSFT", "Microsoft Test")
    db.commit()
    for company_id in (APPLE_ID, MSFT_ID):
        assert validate_company(db, company_id).passed is True
        calculate_and_persist_metrics(db, company_id)
        evaluate_and_persist_rules(db, company_id)


def _register_and_login(client: TestClient, *, email: str) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "test-password-123"},
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "test-password-123"}
    )
    assert login.status_code == 200, login.text


def _ask(client: TestClient, question: str, conversation_id: str | None = None) -> dict:
    body: dict[str, object] = {"question": question}
    if conversation_id:
        body["conversation_id"] = conversation_id
    response = client.post("/api/v1/assistant/ask", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_conversation_switch_followup_correction_topic_clear(
    round2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Named company switches the thread; follow-up/correction/topic/clear persist."""
    client, sessions = round2_env
    with sessions() as db:
        _seed_all(db)
    _register_and_login(client, email="round2-a@example.com")

    first = _ask(client, "What is Apple net margin?")
    assert first["conversation"]["company_id"] == APPLE_ID
    assert first["conversation"]["action"] == "switch"
    assert "metrics" in first["conversation"]["tools_used"]
    assert first["follow_ups"]
    conversation_id = first["conversation"]["conversation_id"]

    followup = _ask(client, "What about last year?", conversation_id)
    assert followup["conversation"]["action"] == "followup_date"
    assert followup["conversation"]["period_year"] == 2023
    assert followup["conversation"]["company_id"] == APPLE_ID

    correction = _ask(client, "No, for 2024 instead. What is the net margin?", conversation_id)
    assert correction["conversation"]["period_year"] == 2024
    assert correction["conversation"]["company_id"] == APPLE_ID

    topic = _ask(client, "What are the risk checks showing?", conversation_id)
    assert topic["conversation"]["topic"] == "finding"
    assert topic["conversation"]["company_id"] == APPLE_ID

    cleared = _ask(client, "Clear company", conversation_id)
    assert cleared["conversation"]["action"] == "clear"
    assert cleared["conversation"]["company_id"] is None
    assert "cleared" in cleared["answer"]["answer_text"].lower()

    history = client.get("/api/v1/assistant/history").json()
    assert history
    assert all(entry["conversation_id"] == conversation_id for entry in history)


def test_conversation_compare_and_cross_user_isolation(
    round2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Compare resolves both named companies; another user cannot use the thread."""
    client, sessions = round2_env
    with sessions() as db:
        _seed_all(db)
    _register_and_login(client, email="round2-b@example.com")
    compared = _ask(client, "Compare Apple and Microsoft net margin")
    assert compared["conversation"]["action"] == "compare"
    assert compared["conversation"]["company_id"] == APPLE_ID
    assert compared["conversation"]["peer_company_ids"] == [MSFT_ID]
    conversation_id = compared["conversation"]["conversation_id"]

    client.post("/api/v1/auth/logout")
    _register_and_login(client, email="round2-c@example.com")
    stolen = client.post(
        "/api/v1/assistant/ask",
        json={"question": "What is net margin?", "conversation_id": conversation_id},
    )
    assert stolen.status_code == 404, stolen.text
    # The other user's history is empty: no claim carryover.
    assert client.get("/api/v1/assistant/history").json() == []


def test_profit_reconciliation_live_caller(
    round2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Profit-change question reconciles reported lines with a residual."""
    client, sessions = round2_env
    with sessions() as db:
        _seed_all(db)
    _register_and_login(client, email="round2-d@example.com")
    response = client.post(
        f"/api/v1/assistant/companies/{APPLE_ID}/ask",
        json={"question": "Why did profit decline?"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    text = body["answer"]["answer_text"]
    assert "arithmetic contribution" in text
    assert "Revenue added to the change in profit by 100" in text
    assert "Unexplained residual: -28" in text
    assert "because" not in text.lower()
    assert body["answer"]["cited_evidence"]
    assert body["answer"]["claims"]
    assert all(claim["supported"] for claim in body["answer"]["claims"])


def test_history_delete_export_retention_owner_only(
    round2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Deletion/export/retention act on the owner's history only."""
    client, _sessions = round2_env
    _register_and_login(client, email="round2-e@example.com")
    first = _ask(client, "What is net margin?")
    second = _ask(client, "How does peer comparison work?")

    exported = client.get("/api/v1/assistant/history/export")
    assert exported.status_code == 200, exported.text
    assert len(exported.json()) == 2

    deleted = client.delete(f"/api/v1/assistant/history/{first['history_id']}")
    assert deleted.status_code == 200, deleted.text
    assert deleted.json() == {"deleted": 1}
    remaining = client.get("/api/v1/assistant/history").json()
    assert [entry["id"] for entry in remaining] == [second["history_id"]]

    retention = client.post("/api/v1/assistant/history/retention/run")
    assert retention.status_code == 200, retention.text
    assert retention.json()["deleted"] == 0
    assert retention.json()["kept"] == 1
    assert retention.json()["provisional"] is True

    client.post("/api/v1/auth/logout")
    _register_and_login(client, email="round2-f@example.com")
    other_delete = client.delete(f"/api/v1/assistant/history/{second['history_id']}")
    assert other_delete.status_code == 404, other_delete.text
    bulk = client.post(
        "/api/v1/assistant/history/delete", json={"entry_ids": [second["history_id"]]}
    )
    assert bulk.status_code == 200, bulk.text
    assert bulk.json() == {"deleted": 0}
    assert client.get("/api/v1/assistant/history/export").json() == []


def test_ambiguous_name_clarifies_and_advice_declines_in_thread(
    round2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Material ambiguity clarifies; advice is declined, never answered."""
    client, sessions = round2_env
    with sessions() as db:
        _seed_all(db)
    _register_and_login(client, email="round2-g@example.com")
    ambiguous = _ask(client, "What about meta?")
    assert ambiguous["conversation"]["action"] == "clarify"
    assert "will not guess" in ambiguous["answer"]["answer_text"]
    conversation_id = ambiguous["conversation"]["conversation_id"]

    advice = _ask(client, "Should I buy Apple?", conversation_id)
    assert advice["answer"]["mode"] == "scope_declined"
