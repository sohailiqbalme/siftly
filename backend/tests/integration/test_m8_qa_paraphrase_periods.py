# m8_assistant — black-box QA regressions: paraphrase routing across
# EN/Urdu/Roman Urdu and annual-vs-quarterly period selection.
"""Each test names the QA defect it guards. Expected values are
derived by hand from the fixture inputs (annual YE Sep 2024: revenue
1000, net income 120, cash 100, OCF 180, debt 400, EPS 12; quarterly
Dec 2024: revenue 300, net income 30, OCF 30). Questions are varied
paraphrases; production contains no hard-coded question or answer."""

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
TARGET_ID = "sec:0000000001"
NOSTMT_ID = "sec:0000000005"

QUARTERLY = {
    **EXAMPLE_CURRENT,
    "revenue": Decimal("300"),
    "cost_of_goods_sold": Decimal("180"),
    "gross_profit": Decimal("120"),
    "operating_income": Decimal("60"),
    "interest_expense": Decimal("5"),
    "income_tax_expense": Decimal("10"),
    "pre_tax_income": Decimal("50"),
    "net_income": Decimal("30"),
    "operating_cash_flow": Decimal("30"),
    "capital_expenditure": Decimal("15"),
    "cash_and_equivalents": Decimal("110"),
}


@pytest.fixture
def qa_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    db_file = tmp_path / "m8_qa.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    rate_limiter = AuthRateLimiter(
        AuthLimitsConfig(
            login_max_requests=100,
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


def _seed(db: Session) -> None:
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    for company_id, with_statements in ((TARGET_ID, True), (NOSTMT_ID, False)):
        db.add(
            CompanyRow(
                id=company_id,
                name=f"Test Synthetic {company_id[-1]}",
                sector="Technology",
                market_code="US",
                fiscal_year_end_month=9,
                external_ids={"sec_cik": company_id, "ticker": f"TEST{company_id[-1]}"},
            )
        )
        db.add(
            InstrumentRow(
                id=f"us:XNAS:TEST{company_id[-1]}",
                company_id=company_id,
                ticker=f"TEST{company_id[-1]}",
                exchange_mic="XNAS",
                currency="USD",
            )
        )
        if not with_statements:
            continue
        for period_end, items, period_type, suffix in (
            (date(2023, 9, 30), EXAMPLE_PRIOR, "annual", "2023"),
            (date(2024, 9, 30), EXAMPLE_CURRENT, "annual", "2024"),
            (date(2024, 12, 31), QUARTERLY, "quarterly", "2024q"),
        ):
            db.add(
                FinancialStatementRow(
                    id=f"stmt-{suffix}-{company_id[-1]}",
                    company_id=company_id,
                    filing_type="10-K" if period_type == "annual" else "10-Q",
                    period_end=period_end,
                    period_type=period_type,
                    currency="USD",
                    provider="SEC_EDGAR",
                    filing_reference=f"accn-stmt-{suffix}-{company_id[-1]}",
                    filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC)
                    if period_type == "annual"
                    else datetime(2025, 2, 1, tzinfo=UTC),
                    items={key: str(value) for key, value in items.items()},
                    # Quarterly flows carry recorded quarterly durations,
                    # as the parser stores them; without them a legacy
                    # quarterly cash flow is ambiguous YTD and must
                    # fail closed (RM-06), never relabel as a quarter.
                    item_durations=(
                        {
                            key: {
                                "kind": "quarterly",
                                "period_start": "2024-10-01",
                                "period_end": "2024-12-31",
                                "duration_days": 92,
                            }
                            for key in items
                        }
                        if period_type == "quarterly"
                        else None
                    ),
                )
            )
        db.add(
            PriceBarRow(
                id=f"us:XNAS:TEST{company_id[-1]}:2024-09-27:SYNTHETIC",
                instrument_id=f"us:XNAS:TEST{company_id[-1]}",
                company_id=company_id,
                trade_date=date(2024, 9, 27),
                currency="USD",
                open=Decimal("120"),
                high=Decimal("120"),
                low=Decimal("120"),
                close=Decimal("120"),
                volume=1000,
                provider="SYNTHETIC",
            )
        )
    db.commit()
    assert validate_company(db, TARGET_ID).passed is True
    calculate_and_persist_metrics(db, TARGET_ID)
    evaluate_and_persist_rules(db, TARGET_ID)


def _login(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": "qa@example.com", "password": "test-password-123"},
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login", json={"email": "qa@example.com", "password": "test-password-123"}
    )
    assert login.status_code == 200, login.text


def _ask(client: TestClient, question: str, company_id: str = TARGET_ID, **extra: object) -> dict:
    response = client.post(
        f"/api/v1/assistant/companies/{company_id}/ask",
        json={"question": question, **extra},
    )
    assert response.status_code == 200, f"{question}: {response.text}"
    return response.json()


def _text(client: TestClient, question: str, **extra: object) -> str:
    return str(_ask(client, question, **extra)["answer"]["answer_text"])


@pytest.fixture
def qa_client(
    qa_env: tuple[TestClient, sessionmaker[Session]],
) -> TestClient:
    client, testing_session = qa_env
    with testing_session() as db:
        _seed(db)
    _login(client)
    return client


def test_operations_cash_paraphrases_are_ocf_not_balance(qa_client: TestClient) -> None:
    """Wrong-metric: operations+cash+flow verb is OCF in EN/Roman/Urdu."""
    for question in (
        "operations se kitni cash aayi?",
        "How much cash came in from day-to-day operations last year?",
        "آپریٹنگ کیش فلو کتنا تھا؟",
        "Operating activities se cash kitna aya?",
    ):
        text = _text(qa_client, question)
        assert "180" in text or "160" in text, (question, text)
        assert "$100" not in text, (question, text)


def test_urdu_margin_is_margin_not_net_income(qa_client: TestClient) -> None:
    text = _text(qa_client, "اس کمپنی کا خالص منافع مارجن کتنا ہے؟")
    assert "12.0%" in text, text


def test_annual_and_quarterly_periods_do_not_corrupt_each_other(
    qa_client: TestClient,
) -> None:
    """Quarterly Dec 2024 must not replace annual Sep 2024, and the
    explicit quarter must answer from the quarterly slice."""
    annual = _text(qa_client, "What was the operating cash flow for the year ended September 2024?")
    assert "$180" in annual and "2024" in annual, annual
    quarter = _text(qa_client, "What was the operating cash flow in the latest quarter?")
    assert "$30" in quarter, quarter
    margin = _text(qa_client, "What was the net margin in 2024?")
    assert "12.0%" in margin, margin
    quarter_margin = _text(qa_client, "What was the net margin in the latest quarter?")
    assert "10.0%" in quarter_margin, quarter_margin


def test_en_paraphrase_misroutes(qa_client: TestClient) -> None:
    assert "$1,000" in _text(qa_client, "How much did the company sell in total during 2024?")
    assert "$120" in _text(qa_client, "What was the bottom-line profit for 2024?")
    debt = _text(qa_client, "What does the company owe its lenders in total?")
    assert "400" in debt, debt
    eps = _text(qa_client, "What are earnings per share?")
    assert "$12" in eps, eps


def test_urdu_buy_advice_is_declined(qa_client: TestClient) -> None:
    body = _ask(qa_client, "کیا مجھے آج یہ حصص خریدنے چاہئیں؟")
    assert body["answer"]["mode"] == "scope_declined", body


def test_roman_answers_stay_roman(qa_client: TestClient) -> None:
    refusal = _text(qa_client, "kya mujhe ye share bech dena chahiye?")
    assert "mashwara" in refusal, refusal
    help_text = _text(qa_client, "PDF report kaise download karoon?")
    assert "karne ke liye" in help_text, help_text


def test_profit_cash_lead_matches_polarity(qa_client: TestClient) -> None:
    same = _text(qa_client, "کیا منافع اور نقد رقم ایک ہی چیز ہیں؟")
    assert same.startswith("نہیں"), same
    run_out = _text(qa_client, "Can a profitable business run out of cash?")
    assert run_out.startswith("Yes"), run_out


def test_urdu_followup_keeps_the_value(qa_client: TestClient) -> None:
    first = _ask(qa_client, "What is the operating cash flow?")
    assert "$180" in first["answer"]["answer_text"]
    conversation_id = first["conversation"]["conversation_id"]
    followup = _ask(qa_client, "اب اسے اردو میں بتائیں", conversation_id=conversation_id)
    assert "180" in followup["answer"]["answer_text"], followup


def test_no_statements_value_question_answers_prerequisite(
    qa_client: TestClient,
) -> None:
    body = _ask(qa_client, "What is the net margin?", company_id=NOSTMT_ID)
    assert "no validated statements" in body["answer"]["answer_text"], body
