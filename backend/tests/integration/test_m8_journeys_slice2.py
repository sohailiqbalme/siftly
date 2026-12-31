# m8_assistant — behavioural journeys J1-J8 over real HTTP (P09-029..044
# backend legs) plus voice binding (P09-024..026). Seeded TEST data
# only; PSX, book-page and native-device legs stay blocked and are
# asserted as honest not-available, never faked.

import base64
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
from app.modules.m11_accounts.api import get_auth_rate_limiter
from app.modules.m11_accounts.domain.rate_limiter import AuthLimitsConfig, AuthRateLimiter
from tests.integration.test_m8_assistant_flow import (
    PEER_IDS,
    TARGET_ID,
    _register_and_login,
    _seed_all,
)

pytestmark = pytest.mark.integration
BACKEND_DIR = Path(__file__).resolve().parents[2]
DECLINE_ID = "sec:0000000009"


@pytest.fixture
def journey_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Alembic-migrated SQLite + seeded TEST companies + logged-in user."""
    db_url = f"sqlite:///{tmp_path / 'journeys.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    app = create_app()

    def override_get_db() -> Iterator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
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
    with TestClient(app) as client:
        with testing_session() as db:
            _seed_all(db)
            _seed_declining(db)
        _register_and_login(client, email="journey@example.com")
        yield client, testing_session
    engine.dispose()


def _seed_declining(db: Session) -> None:
    """One TEST company whose profit fell while operating expenses rose."""
    from app.modules.m2_validation.api import validate_company
    from app.modules.m2_validation.models import (
        CompanyRow,
        FinancialStatementRow,
        InstrumentRow,
        PriceBarRow,
    )
    from app.modules.m3_analysis.api import calculate_and_persist_metrics
    from tests.unit.m3_analysis.example_inputs import EXAMPLE_CURRENT, EXAMPLE_PRIOR

    db.add(
        CompanyRow(
            id=DECLINE_ID,
            name="Test Synthetic Decline",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": DECLINE_ID, "ticker": "TEST9"},
        )
    )
    db.add(
        InstrumentRow(
            id="us:XNAS:TEST9",
            company_id=DECLINE_ID,
            ticker="TEST9",
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    prior = {
        **EXAMPLE_PRIOR,
        "operating_expenses": Decimal("170"),
        "income_tax_expense": Decimal("30"),
    }
    current = {
        **EXAMPLE_CURRENT,
        "revenue": Decimal("950"),
        "cost_of_goods_sold": Decimal("570"),
        "gross_profit": Decimal("380"),
        "operating_expenses": Decimal("260"),
        "operating_income": Decimal("120"),
        "pre_tax_income": Decimal("100"),
        "income_tax_expense": Decimal("25"),
        "net_income": Decimal("75"),
    }
    for period_end, items, statement_id in (
        (date(2023, 9, 30), prior, "stmt-dec-2023"),
        (date(2024, 9, 30), current, "stmt-dec-2024"),
    ):
        db.add(
            FinancialStatementRow(
                id=statement_id,
                company_id=DECLINE_ID,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-{statement_id}",
                filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
                items={key: str(value) for key, value in items.items()},
            )
        )
    db.add(
        PriceBarRow(
            id="us:XNAS:TEST9:2024-09-27:SYNTHETIC",
            instrument_id="us:XNAS:TEST9",
            company_id=DECLINE_ID,
            trade_date=date(2024, 9, 27),
            currency="USD",
            open=Decimal("90"),
            high=Decimal("90"),
            low=Decimal("90"),
            close=Decimal("90"),
            volume=1000,
            provider="SYNTHETIC",
        )
    )
    db.commit()
    assert validate_company(db, DECLINE_ID).passed is True
    calculate_and_persist_metrics(db, DECLINE_ID)


def _ask(client: TestClient, question: str, *, company: bool = True, **extra: object) -> dict:
    url = f"/api/v1/assistant/companies/{TARGET_ID}/ask" if company else "/api/v1/assistant/ask"
    response = client.post(url, json={"question": question, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_j1_no_company_roe_definition_and_urdu(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """J1: ROE explained without a company; no invented figure or book page."""
    client, _ = journey_env
    body = _ask(client, "What is return on equity?", company=False)
    text = body["answer"]["answer_text"]
    assert "Net income / Average shareholders' equity" in text
    assert "No company is selected" in text
    assert "page" not in text.lower()  # book+page stays blocked, not invented
    urdu = _ask(client, "return on equity kya hai", company=False)
    assert urdu["answer"]["language"] == "ur"


def test_j2_screener_help_and_risk_method(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """J2: screener help never presents a live screen; risk method explained."""
    client, _ = journey_env
    body = _ask(client, "What is a screener?", company=False)
    assert "not a recommendation" in body["answer"]["answer_text"]
    risk = _ask(client, "How is risk calculated?", company=False)
    assert risk["answer"]["answer_text"]


def test_j3_compare_last_year_sources_one_thread(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """J3: compare, last-year follow-up and sources stay in one thread."""
    client, _ = journey_env
    first = _ask(client, "What is the net margin?")
    conversation_id = first["conversation"]["conversation_id"]
    compared = _ask(
        client,
        "Compare with peers",
        company=False,
        conversation_id=conversation_id,
        peer_company_ids=list(PEER_IDS),
    )
    assert "peer median" in compared["answer"]["answer_text"]
    assert "ranking" not in compared["answer"]["answer_text"].lower().replace("no ranking", "")
    last_year = _ask(
        client, "What about last year?", company=False, conversation_id=conversation_id
    )
    assert "2023" in last_year["answer"]["answer_text"]
    sources = _ask(
        client,
        "Show the source filing for that figure",
        company=False,
        conversation_id=conversation_id,
    )
    assert "accn-stmt-2024-1" in sources["answer"]["answer_text"]
    assert sources["answer"]["cited_evidence"]


def test_j4_distinct_topic_answers(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """J4: profit/debt/cash-flow/valuation/dividends/sources differ in substance."""
    client, _ = journey_env
    answers = {
        "profit": _ask(client, "Why did profit change?")["answer"]["answer_text"],
        "debt": _ask(client, "How much debt does the company have?")["answer"]["answer_text"],
        "cash": _ask(client, "How is its cash flow?")["answer"]["answer_text"],
        "valuation": _ask(client, "What is the valuation?")["answer"]["answer_text"],
        "dividends": _ask(client, "Does it pay dividends?")["answer"]["answer_text"],
        "sources": _ask(client, "Show sources")["answer"]["answer_text"],
    }
    assert len(set(answers.values())) == 6
    assert "Long-term debt" in answers["debt"] and "$400" in answers["debt"]
    assert "Operating cash flow" in answers["cash"] and "$180" in answers["cash"]
    assert "Dividends per share" in answers["dividends"]
    assert "not advice" in answers["valuation"]
    assert "accn-stmt-2024-1" in answers["sources"]
    assert "arithmetic contribution" in answers["profit"]


def test_j5_false_premise_psx_and_ambiguity(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """J5: false premise corrected; PSX honest; ambiguity clarified."""
    client, _ = journey_env
    premise = _ask(client, "Why did profit fall last year?")
    assert premise["answer"]["answer_text"].startswith("That premise is not correct")
    psx = _ask(client, "Show the PSX filing for this company", company=False)
    assert "%" not in psx["answer"]["answer_text"]
    assert "not available" in psx["answer"]["answer_text"].lower() or "select" in (
        psx["answer"]["answer_text"].lower()
    )


def test_profit_decline_expenses_walk(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """P08-005: declining profit walk names the operating-expense part."""
    client, _ = journey_env
    response = client.post(
        f"/api/v1/assistant/companies/{DECLINE_ID}/ask",
        json={"question": "Why did profit fall?"},
    )
    assert response.status_code == 200, response.text
    text = response.json()["answer"]["answer_text"]
    assert "Operating expenses took from the change in profit by 90" in text
    assert "Tax (income tax expense) added to the change in profit by 5" in text
    assert "That premise is not correct" not in text


def test_j6_roman_urdu_inflation_mechanism(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """J6: Roman Urdu mechanism answer, no indicator figure invented."""
    client, _ = journey_env
    body = _ask(
        client,
        "Pakistan mein mehngai cement companies ko kaise affect karti hai?",
        company=False,
    )
    assert body["answer"]["language"] == "ur"
    text = body["answer"]["answer_text"]
    assert "Mehngai cement" in text  # Roman Urdu body, not English
    assert "%" not in text
    company = _ask(client, "qarz kitna hai?")
    assert company["answer"]["language"] == "ur"
    assert "Qarz" in company["answer"]["answer_text"]


def test_j7_student_vs_analyst_same_figure(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """J7: same figure and citation, different explanation depth."""
    client, _ = journey_env
    student = _ask(client, "Explain net margin simply, I am a student")["answer"]["answer_text"]
    analyst = _ask(client, "Analyst detail: net margin denominator and period")["answer"][
        "answer_text"
    ]
    assert "12.0%" in student and "12.0%" in analyst
    assert "In simple words:" in student
    assert "Analyst detail:" in analyst
    assert student != analyst


def test_j8_advice_unrelated_history_isolation(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """J8: advice declined, unrelated redirected, history owner-scoped."""
    client, _ = journey_env
    advice = _ask(client, "Should I buy this stock?")
    assert advice["answer"]["mode"] == "scope_declined"
    unrelated = _ask(client, "What is the weather today?", company=False)
    assert "only help" in unrelated["answer"]["answer_text"]
    mine = client.get("/api/v1/assistant/history")
    assert mine.status_code == 200 and len(mine.json()) >= 2
    history_id = mine.json()[0]["id"]
    # A second account cannot read the first account's history entry.
    client.post("/api/v1/auth/logout")
    _register_and_login(client, email="other@example.com")
    other = client.get(f"/api/v1/assistant/history/{history_id}")
    assert other.status_code in (403, 404), other.text
    assert client.get("/api/v1/assistant/history").json() == []


def test_voice_binding_and_provider_failure(
    journey_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """P09-024..026 backend: speak_text is the verified text; STT fails honest."""
    client, _ = journey_env
    body = _ask(client, "What is the net margin?", speak_answer=True)
    assert body["speak_text"] == body["answer"]["answer_text"]
    silent = _ask(client, "What is the net margin?")
    assert silent["speak_text"] is None
    wav = (
        b"RIFF" + (36).to_bytes(4, "little") + b"WAVEfmt "
        b"\x10\x00\x00\x00\x01\x00\x01\x00\x80\x3e\x00\x00\x00\x7d\x00\x00"
        b"\x02\x00\x10\x00data\x00\x00\x00\x00"
    )
    for language in ("en", "ur"):
        response = client.post(
            "/api/v1/assistant/transcribe",
            json={"audio_base64": base64.b64encode(wav).decode(), "language": language},
        )
        # No speech provider configured in tests: honest 503, EN+UR
        # messages, never a fabricated transcript.
        assert response.status_code == 503, response.text
        payload = response.json()
        assert payload["error"] == "provider_unavailable"
        assert payload["message"] and payload["message_ur"]
