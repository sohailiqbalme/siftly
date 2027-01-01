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
PEER_IDS = ("sec:0000000002", "sec:0000000003", "sec:0000000004")
NOSTMT_ID = "sec:0000000005"
LEGACY_ID = "sec:0000000006"
# Cash balance reported, no cash-flow lines: a flow question must
# answer not available, never the balance.
NOCF_ID = "sec:0000000007"
# Annual peer net incomes on revenue 1000: margins 6%, 10%, 20%.
PEER_NET_INCOME = {
    "sec:0000000002": Decimal("60"),
    "sec:0000000003": Decimal("100"),
    "sec:0000000004": Decimal("200"),
}

JUNE_QUARTERLY = {
    **EXAMPLE_CURRENT,
    "revenue": Decimal("200"),
    "cost_of_goods_sold": Decimal("120"),
    "gross_profit": Decimal("80"),
    "operating_income": Decimal("40"),
    "interest_expense": Decimal("5"),
    "income_tax_expense": Decimal("8"),
    "pre_tax_income": Decimal("35"),
    "net_income": Decimal("10"),
    "operating_cash_flow": Decimal("20"),
    "capital_expenditure": Decimal("8"),
    "cash_and_equivalents": Decimal("95"),
    "trade_receivables": Decimal("88"),
}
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
    for company_id, with_statements in (
        (TARGET_ID, True),
        *((peer_id, True) for peer_id in PEER_IDS),
        (NOSTMT_ID, False),
        (LEGACY_ID, True),
        (NOCF_ID, True),
    ):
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
        annual_current = dict(EXAMPLE_CURRENT)
        if company_id in PEER_NET_INCOME:
            annual_current["net_income"] = PEER_NET_INCOME[company_id]
        periods = [
            (date(2023, 9, 30), EXAMPLE_PRIOR, "annual", "2023"),
            (date(2024, 9, 30), annual_current, "annual", "2024"),
        ]
        if company_id == TARGET_ID:
            # Later quarters after the annual period: they must not
            # replace annual answers or collapse peer comparison.
            periods += [
                (date(2024, 6, 30), JUNE_QUARTERLY, "quarterly", "2024q2"),
                (date(2024, 12, 31), QUARTERLY, "quarterly", "2024q"),
            ]
        if company_id == NOCF_ID:
            no_cf = {
                key: value
                for key, value in annual_current.items()
                if key not in ("operating_cash_flow", "capital_expenditure")
            }
            periods = [(date(2024, 9, 30), no_cf, "annual", "2024")]
        if company_id == LEGACY_ID:
            # Quarterly cash lines with no recorded duration and no
            # period bounds: one quarter vs year-to-date cannot be
            # proven, so quarterly cash flow must fail closed.
            periods = [
                (date(2024, 9, 30), annual_current, "annual", "2024"),
                (
                    date(2024, 12, 31),
                    {
                        **QUARTERLY,
                        "operating_cash_flow": Decimal("45"),
                        "capital_expenditure": Decimal("15"),
                        "cash_and_equivalents": Decimal("77"),
                    },
                    "quarterly",
                    "2024q",
                ),
            ]
        for period_end, items, period_type, suffix in periods:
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
                                "period_start": (
                                    "2024-04-01" if period_end.month == 6 else "2024-10-01"
                                ),
                                "period_end": period_end.isoformat(),
                                "duration_days": 91,
                            }
                            for key in items
                        }
                        if period_type == "quarterly" and company_id == TARGET_ID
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
    for company_id in (TARGET_ID, *PEER_IDS, LEGACY_ID, NOCF_ID):
        assert validate_company(db, company_id).passed is True
        calculate_and_persist_metrics(db, company_id)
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


def test_peers_annual_despite_later_quarter(qa_client: TestClient) -> None:
    """Peer comparison anchors annual-annual even with a later quarter."""
    for payload in (
        {"peer_company_ids": list(PEER_IDS)},
        {"peer_company_ids": list(PEER_IDS), "period_type": "annual"},
    ):
        response = qa_client.post(f"/api/v1/peers/companies/{TARGET_ID}", json=payload)
        assert response.status_code == 201, response.text
        comparisons = response.json()["comparison"]["comparisons"]
        margin = next(item for item in comparisons if item["metric_id"] == "MET-005")
        assert margin["status"] == "comparable", margin
        assert Decimal(margin["target_value"]) == Decimal("0.12")
        assert Decimal(margin["peer_median"]) == Decimal("0.10")
        assert Decimal(margin["peer_min"]) == Decimal("0.06")
        assert Decimal(margin["peer_max"]) == Decimal("0.20")
    text = _text(
        qa_client,
        "Compare annual net margin with peers",
        peer_company_ids=list(PEER_IDS),
    )
    assert "12.0%" in text and "10.0%" in text, text


def test_explicit_quarter_month_and_quarterly_cash_lines(
    qa_client: TestClient,
) -> None:
    """Explicit month selects that quarter; recorded quarterly
    durations make OCF/capex/FCF available for that quarter."""
    june = _text(qa_client, "What was net income in the quarter ending June 2024?")
    assert "$10" in june and "$30" not in june, june
    december_ocf = _text(qa_client, "Operating cash flow for the quarter ending December 2024?")
    assert "$30" in december_ocf, december_ocf
    december_capex = _text(qa_client, "Capital expenditure in the quarter ending December 2024?")
    assert "$15" in december_capex, december_capex
    december_fcf = _text(qa_client, "Free cash flow for the quarter ending December 2024?")
    assert "$15" in december_fcf, december_fcf


def test_fresh_meaning_paraphrases_resolve_concept(
    qa_client: TestClient,
) -> None:
    """Meaning paraphrases answer their concept, never an ingredient."""
    cases = (
        (
            "For each dollar of sales, how much stayed after the direct "
            "cost of making what was sold?",
            "40.0%",
            "$1,000",
        ),
        (
            "How much of revenue remained after everyday running expenses?",
            "20.0%",
            "$1,000",
        ),
        ("farokht ke har hisse mein se kitna saaf munafa bacha?", "12.0%", "$120"),
        ("Kitna munafa har share ke hisse mein aata hai?", "$12", "$120"),
        (
            "Malikan ke lagaye hue paisay ke muqable mein munafa kitna hai?",
            "21.1%",
            None,
        ),
        ("Kul asason ke muqable munafa kitna banta hai?", "8.3%", None),
        ("Saz o saman khareedne ke baad kitni naqdi bach gayi?", "$120", "$100"),
        (
            "What cash did the everyday business bring in during the full financial year?",
            "$180",
            "$100",
        ),
        (
            "Short-term bills ada karne ke liye assets kitne hain, ratio mein batao?",
            "2",
            None,
        ),
        ("Grahakon ne abhi kitna udhaar dena hai?", "$120", None),
    )
    for question, expected, forbidden in cases:
        text = _text(qa_client, question)
        assert expected in text, (question, text)
        if forbidden is not None:
            assert forbidden not in text, (question, text)


def test_urdu_roman_value_paraphrases_and_script(
    qa_client: TestClient,
) -> None:
    urdu_ocf = _text(qa_client, "روزمرہ کاروبار سے کتنی نقدی اندر آئی؟")
    assert "180" in urdu_ocf, urdu_ocf
    urdu_revenue = _text(qa_client, "پورے سال کی کل فروخت کتنی رہی؟")
    assert "1,000" in urdu_revenue, urdu_revenue
    roman_ocf = _text(qa_client, "aam karobar chalane se kitni naqdi andar aayi?")
    assert "$180" in roman_ocf, roman_ocf
    assert not any("\u0600" <= char <= "\u06ff" for char in roman_ocf), roman_ocf
    roman_balance = _text(qa_client, "bank mein kitni naqdi mojood hai?")
    assert "$100" in roman_balance, roman_balance
    assert not any("\u0600" <= char <= "\u06ff" for char in roman_balance), roman_balance


def test_unrelated_and_ambiguous_questions_do_not_dump(
    qa_client: TestClient,
) -> None:
    unrelated = _text(qa_client, "What were its water usage figures last year?")
    assert "$1,000" not in unrelated and "12.0%" not in unrelated, unrelated
    ambiguous = _text(qa_client, "Cash left after paying suppliers - how much?")
    assert "$100" not in ambiguous and "$180" not in ambiguous, ambiguous


def test_conversation_period_switch_and_definition_referent(
    qa_client: TestClient,
) -> None:
    first = _ask(qa_client, "What is the operating cash flow?")
    assert "$180" in first["answer"]["answer_text"]
    switched = _ask(
        qa_client,
        "What is it for the quarter ending December 2024?",
        conversation_id=first["conversation"]["conversation_id"],
    )
    assert "$30" in switched["answer"]["answer_text"], switched
    definition = qa_client.post("/api/v1/assistant/ask", json={"question": "What is net margin?"})
    assert definition.status_code == 200, definition.text
    conversation_id = definition.json()["conversation"]["conversation_id"]
    value = _ask(qa_client, "What is it for this company?", conversation_id=conversation_id)
    assert "12.0%" in value["answer"]["answer_text"], value


def test_derived_cues_resolve_exact_concept_or_clarify(qa_client: TestClient) -> None:
    """Fresh paraphrases: derived cues never fall back to ingredients."""
    cases = (
        (
            "Did everyday trading leave the business with more cash "
            "coming in than going out in the latest quarter?",
            "$30",
            "$110",
        ),
        ("Munafa kul wasail par kitna banta hai?", "8.3%", "$120"),
        (
            "Har sau rupay ki bikri mein aakhir mein kitna munafa reh gaya?",
            "12.0%",
            "$1,000",
        ),
        (
            "Sales mein se products banane ka kharcha nikaal kar kitna percent reh gaya?",
            "40.0%",
            "$1,000",
        ),
        ("Asal kaam kaj ne saal bhar mein cash paida ki ya khatam ki?", "$180", "$100"),
        (
            "Teen mahine December tak operations ki cash musbat thi ya manfi?",
            "$30",
            "$110",
        ),
    )
    for question, expected, forbidden in cases:
        text = _text(qa_client, question)
        assert expected in text, (question, text)
        assert forbidden not in text, (question, text)
        assert "premise is not correct" not in text, (question, text)
    for question in (
        "Cash suppliers ko ada karne ke baad kitni bachi?",
        "Revenue per share kitna hai?",
        "Munafa kis cheez ke muqable mein kitna hai?",
        "What share of sales was left?",
    ):
        text = _text(qa_client, question)
        assert "calculated figure" in text or "margin" in text, (question, text)
        assert "$1,000" not in text and "$120" not in text and "$100" not in text, (
            question,
            text,
        )


def test_general_concepts_value_vs_definition_and_export_steps(
    qa_client: TestClient,
) -> None:
    """Inventory/DPS/depreciation/ROE resolve by intent; export gives steps."""
    assert "$150" in _text(qa_client, "What is the value of goods held in storage?")
    dps = _text(qa_client, "How much dividend was paid for each share?")
    assert "$3" in dps and "not available" not in dps, dps
    assert "$50" in _text(qa_client, "What was the wear and tear charge?")
    assert "21.1%" in _text(qa_client, "How much return on owners funds?")
    for question, expected in (
        ("What does inventory mean?", "goods the company holds for sale"),
        ("What does depreciation mean?", "spreads the cost"),
        ("dividend per share ka matlab kya hai?", "har share par diya gaya dividend"),
        ("What does return on owners funds mean?", "owners have put in"),
    ):
        text = _text(qa_client, question)
        assert expected in text, (question, text)
    steps = _text(qa_client, "How do I export a spreadsheet?")
    assert "Report (Excel)" in steps and "Save this analysis" in steps, steps
    roman_steps = _text(qa_client, "spreadsheet export kaise karoon?")
    assert "Report (Excel)" in roman_steps, roman_steps
    assert not any("\u0600" <= char <= "\u06ff" for char in roman_steps), roman_steps


def test_quarterly_cash_flow_duration_policy(qa_client: TestClient) -> None:
    """Recorded quarterly duration answers; no duration fails closed."""
    june = _text(qa_client, "June quarter mein asal karobar ne kitni cash banayi?")
    assert "$20" in june and "$95" not in june, june
    for question in (
        "Operating cash flow for the quarter ending December 2024?",
        "Capital expenditure in the quarter ending December 2024?",
        "Free cash flow for the quarter ending December 2024?",
        "Teen mahine December tak operations ki cash musbat thi ya manfi?",
    ):
        text = _text(qa_client, question, company_id=LEGACY_ID)
        assert "not available" in text, (question, text)
        assert "duration" in text, (question, text)
        assert "$77" not in text and "$45" not in text, (question, text)
        assert "premise is not correct" not in text, (question, text)


def test_conversation_referent_sibling_and_roman_script(qa_client: TestClient) -> None:
    """Topic retention across Urdu/Roman referents and script requests."""
    definition = qa_client.post("/api/v1/assistant/ask", json={"question": "What is gross margin?"})
    assert definition.status_code == 200, definition.text
    conversation_id = definition.json()["conversation"]["conversation_id"]
    value = _ask(qa_client, "اب اسی کمپنی کے لیے دکھائیں", conversation_id=conversation_id)
    assert "40.0%" in value["answer"]["answer_text"], value
    operating = _ask(qa_client, "What about the operating one?", conversation_id=conversation_id)
    assert "20.0%" in operating["answer"]["answer_text"], operating
    roman = _ask(qa_client, "Roman Urdu mein batao", conversation_id=conversation_id)
    roman_text = roman["answer"]["answer_text"]
    assert "20.0%" in roman_text, roman
    assert not any("\u0600" <= char <= "\u06ff" for char in roman_text), roman_text
    urdu = _ask(qa_client, "اب اردو میں بتائیں", conversation_id=conversation_id)
    assert "20.0%" in urdu["answer"]["answer_text"], urdu
    translated = _ask(qa_client, "Translate that into Roman Urdu", conversation_id=conversation_id)
    translated_text = translated["answer"]["answer_text"]
    assert "20.0%" in translated_text, translated
    assert not any("\u0600" <= char <= "\u06ff" for char in translated_text), translated_text


def test_peer_paraphrase_future_and_unstored_topic(qa_client: TestClient) -> None:
    peers = _text(
        qa_client,
        "doosri companies ke muqable mein net margin kaisa hai?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "12.0%" in peers and "10.0%" in peers, peers
    future = _text(qa_client, "What will revenue be next year?")
    assert "not been reported yet" in future and "$1,000" not in future, future
    emissions = _text(qa_client, "What were its carbon emissions last year?")
    assert "$1,000" not in emissions and "12.0%" not in emissions, emissions
    assert "can't answer" in emissions or "not available" in emissions, emissions


def test_derived_framing_families_resolve_or_clarify(qa_client: TestClient) -> None:
    """Fresh derived framings resolve exact in EN/Urdu/Roman or clarify.

    Per-hundred/slice-of-sales, before-interest-and-tax, single-share,
    against-resources/owners and trading put/take-cash framings are
    derived figures: the ingredient line inside them (net income,
    revenue, cash balance) is never the answer.
    """
    cases = (
        (
            "Out of every hundred dollars customers paid in, how many "
            "dollars remained as final earnings?",
            "12.0%",
            "$120",
        ),
        (
            "Before interest and taxes, what portion of turnover does "
            "the core business retain as operating profit?",
            "20.0%",
            "$120",
        ),
        ("What part of annual profit is attributable to one single share?", "$12", "$120"),
        (
            "Measured against the total resources under its control, "
            "what percentage profit did it earn?",
            "8.3%",
            "$120",
        ),
        (
            "Did ordinary trading take cash out of the business or put it in, and by how much?",
            "$180",
            "$100",
        ),
        ("ہر سو روپے کی فروخت میں سے آخر میں کتنا منافع بچا؟", "12.0%", "$120"),
        ("Har sau rupay ki bikri mein se aakhir mein kitna munafa bacha?", "12.0%", "$120"),
        ("Ek single share ko saal ke munafe mein se kitna milta hai?", "$12", "$120"),
        ("ایک حصص کو سال کے منافع میں سے کتنا ملتا ہے؟", "12", "$120"),
        (
            "Malikan ke lagaye paisay ke against munafa kitna percent banta hai?",
            "21.1%",
            "$120",
        ),
        ("تمام وسائل کے مقابلے میں منافع کتنا فیصد بنا؟", "8.3%", "$120"),
        ("Rozmarra tijarat ne naqdi andar dali ya bahar nikali, kitni?", "$180", "$100"),
        ("روزمرہ تجارت نے نقدی اندر ڈالی یا باہر نکالی، کتنی؟", "180", "$100"),
        ("Saz o saman ki khareed ke baad kitni raqam reh gayi?", "$120", "$100"),
    )
    for question, expected, forbidden in cases:
        text = _text(qa_client, question)
        assert expected in text, (question, text)
        assert forbidden not in text, (question, text)
        assert "Verified figure" not in text, (question, text)
    # Unresolved derived framings clarify like the Roman gate, in
    # English too — never an ingredient line.
    for question in (
        "Out of every hundred units, how much profit survived?",
        "What share of earnings was left over?",
        "Before interest and tax, how much did it earn?",
    ):
        text = _text(qa_client, question)
        assert "calculated figure" in text or "margin" in text, (question, text)
        assert "$120" not in text and "$1,000" not in text and "$100" not in text, (
            question,
            text,
        )


def test_fcf_followup_and_value_with_company(qa_client: TestClient) -> None:
    """After-equipment-left follow-up is FCF; bare what-is with a
    company answers the FCF value, meaning stays a definition."""
    first = _ask(qa_client, "What was the operating cash flow?")
    assert "$180" in first["answer"]["answer_text"]
    conversation_id = first["conversation"]["conversation_id"]
    followup = _ask(
        qa_client, "After paying for new machinery, what remained?", conversation_id=conversation_id
    )
    text = followup["answer"]["answer_text"]
    assert "$120" in text and "$60" not in text, text
    urdu = _ask(qa_client, "مشینری خریدنے کے بعد کتنا بچا؟", conversation_id=conversation_id)
    assert "120" in urdu["answer"]["answer_text"], urdu
    value = _text(qa_client, "What is free cash flow?")
    assert "$120" in value, value
    meaning = _text(qa_client, "What does free cash flow mean?")
    assert "$120" not in meaning, meaning


def test_peer_followup_urdu_roman_labelled(qa_client: TestClient) -> None:
    """Peer follow-up compares the carried figure, labelled in the
    question's language/script; no bare decimal dump in any script."""
    first = _ask(qa_client, "What was the net margin in 2024?")
    conversation_id = first["conversation"]["conversation_id"]
    followup = _ask(
        qa_client,
        "How does that compare with peers?",
        conversation_id=conversation_id,
        peer_company_ids=list(PEER_IDS),
    )
    text = followup["answer"]["answer_text"]
    assert "peer median Net margin is 10.0%" in text, text
    assert "peer range minimum Net margin is 6.0%" in text, text
    assert "peer range maximum Net margin is 20.0%" in text, text
    assert "Verified figure" not in text, text
    urdu = _text(qa_client, "ہم عصر کمپنیوں سے موازنہ کریں", peer_company_ids=list(PEER_IDS))
    assert "Verified figure" not in urdu, urdu
    assert "ہم عصر" in urdu and "وسط" in urdu, urdu
    roman = _text(
        qa_client,
        "peer companies ke muqable mein net margin kaisa hai?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "Peer median" in roman and "10.0%" in roman, roman
    assert not any("\u0600" <= char <= "\u06ff" for char in roman), roman
    paraphrase = _text(
        qa_client,
        "How does it stack up against similar firms on net margin?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "peer median Net margin is 10.0%" in paraphrase, paraphrase


def test_urdu_roman_quarter_month_parity(qa_client: TestClient) -> None:
    """Urdu/Roman June-quarter wording selects June, never December."""
    for question in (
        "جون والی سہ ماہی کی کل فروخت کتنی تھی؟",
        "2024 کے جون والی سہ ماہی میں فروخت کتنی رہی؟",
        "سہ ماہی جو جون میں ختم ہوئی اس کی فروخت کتنی تھی؟",
        "June wali seh mahi ki farokht kitni thi?",
    ):
        text = _text(qa_client, question)
        assert "$200" in text, (question, text)
        assert "$300" not in text, (question, text)


def test_qualified_profit_lines_and_urdu_rate_dps(qa_client: TestClient) -> None:
    """Gross/retained amounts and Urdu margin-rate/DPS resolve exact.

    Fixture annual: gross profit 400, retained earnings 300, net
    income 120 (12.0%), DPS 3, EPS 12; December quarter margin 10.0%.
    """
    gross = _text(
        qa_client,
        "Gross earnings in dollars before day-to-day running expenses were how much?",
    )
    assert "$400" in gross and "$120" not in gross, gross
    retained = _text(qa_client, "Accumulated earnings kept within the company total how much?")
    assert "$300" in retained and "$120" not in retained, retained
    urdu_margin = _text(qa_client, "مجموعی منافع کی شرح کتنی ہے؟")
    assert "40.0%" in urdu_margin, urdu_margin
    urdu_quarter_margin = _text(qa_client, "دسمبر والی سہ ماہی میں خالص منافع کی شرح کتنی رہی؟")
    assert "10.0%" in urdu_quarter_margin and "12.0%" not in urdu_quarter_margin, (
        urdu_quarter_margin
    )
    urdu_dps = _text(qa_client, "ہر حصے پر کتنا منافع دیا گیا؟")
    assert "3" in urdu_dps and "$12" not in urdu_dps, urdu_dps
    urdu_eps = _text(qa_client, "فی حصص آمدنی کتنی ہے؟")
    assert "12" in urdu_eps, urdu_eps


def test_period_negation_and_peer_anchor(qa_client: TestClient) -> None:
    """Explicit annual-not-quarter wins; peer topic anchors one metric."""
    annual = _text(
        qa_client,
        "Full-year net margin, rather than the quarterly figure, for 2024?",
    )
    assert "12.0%" in annual and "10.0%" not in annual, annual
    quarter = _text(qa_client, "Quarterly net margin, not the annual figure?")
    assert "10.0%" in quarter and "12.0%" not in quarter, quarter
    peers = _text(
        qa_client,
        "Profitability versus rival companies?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "peer median Net margin is 10.0%" in peers, peers
    assert "Revenue growth" not in peers and "Gross margin" not in peers, peers
    urdu_peers = _text(
        qa_client,
        "ہم عصر کمپنیوں کے مقابلے میں خالص منافع کی شرح کیسی ہے؟",
        peer_company_ids=list(PEER_IDS),
    )
    assert "10.0%" in urdu_peers, urdu_peers


def test_cash_pair_and_line_aliases(qa_client: TestClient) -> None:
    """Cash held vs generated both shown; line aliases resolve."""
    pair = _text(
        qa_client,
        "Cash in the bank at period end compared with cash operations brought in - how much each?",
    )
    assert "$100" in pair and "$180" in pair, pair
    assert "Cash and equivalents" in pair and "Operating cash flow" in pair, pair
    cases = (
        ("Top-line figure for the year?", "$1,000"),
        ("COGS amount for the year?", "$600"),
        ("Tax bill for the year?", "$40"),
        ("Assets in total at year end?", "$1,500"),
        ("Number of shares in issue?", "Shares outstanding"),
    )
    for question, expected in cases:
        text = _text(qa_client, question)
        assert expected in text, (question, text)


def test_urdu_ocf_june_revenue_roe_definition_parity(qa_client: TestClient) -> None:
    """Urdu OCF/June revenue values; ROE definition needs no company."""
    ocf = _text(qa_client, "کاروبار سے نقدی کتنی اندر آئی؟")
    assert "180" in ocf and "100" not in ocf, ocf
    june = _text(qa_client, "جون والی سہ ماہی کی آمدنی کتنی تھی؟")
    assert "$200" in june and "$300" not in june, june
    definition = qa_client.post(
        "/api/v1/assistant/ask", json={"question": "ایکویٹی پر واپسی کیا ہوتا ہے؟"}
    )
    assert definition.status_code == 200, definition.text
    text = definition.json()["answer"]["answer_text"]
    assert "مالکان" in text, text
    assert "دستیاب نہیں" not in text, text


def test_peer_anchor_gate_gross_expenses_and_profit_bills(qa_client: TestClient) -> None:
    """Fresh variants: peer topic resolves, gross-before-expenses and
    the general profit-versus-bills mechanism never substitute."""
    peers = _text(
        qa_client,
        "Profitability compared with peer companies?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "peer median Net margin is 10.0%" in peers, peers
    assert "Revenue growth" not in peers, peers
    gross = _text(qa_client, "Earnings before day-to-day expenses, in money terms?")
    assert "$400" in gross and "$120" not in gross, gross
    cogs = _text(qa_client, "How much did goods sold cost the company?")
    assert "$600" in cogs and "Inventory" not in cogs, cogs
    pair = _text(
        qa_client,
        "Cash on hand versus cash from operations - both figures?",
    )
    assert "$100" in pair and "$180" in pair, pair
    general = qa_client.post(
        "/api/v1/assistant/ask",
        json={"question": "Can a firm earn a profit and still struggle to pay bills?"},
    )
    assert general.status_code == 200, general.text
    text = general.json()["answer"]["answer_text"]
    assert "cash" in text.lower(), text
    assert "select" not in text.lower(), text


def test_retained_roe_contrast_cogs_book_multiple_fresh(qa_client: TestClient) -> None:
    """Fresh paraphrases: retained/ROE/EPS-contrast/COGS/P-B exact.

    Fixture annual: retained 300, ROE 21.1%, EPS 12, DPS 3,
    COGS 600, revenue 1000, price-to-book 2.00x, price-to-earnings
    10.00x. The neighbouring figure must never substitute.
    """
    retained = _text(
        qa_client,
        "Profits accumulated over previous years and still held inside "
        "the company instead of being distributed total how much?",
    )
    assert "$300" in retained and "21.1%" not in retained, retained
    urdu_retained = _text(
        qa_client, "پچھلے سالوں کا منافع ایکویٹی میں موجود ہے، تقسیم نہیں ہوا، کتنا ہے؟"
    )
    assert "300" in urdu_retained and "21.1%" not in urdu_retained, urdu_retained
    roe = _text(qa_client, "Earnings were what fraction of shareholder capital?")
    assert "21.1%" in roe and "$120" not in roe, roe
    eps = _text(qa_client, "Per share, what was earned rather than distributed?")
    assert "$12" in eps and "$3" not in eps, eps
    dps = _text(qa_client, "What was paid out for each share, rather than earned?")
    assert "$3" in dps and "$12" not in dps, dps
    cogs = _text(qa_client, "How much did producing the goods that were sold cost directly?")
    assert "$600" in cogs and "$1,000" not in cogs, cogs
    book = _text(qa_client, "The share price is how many times equity per share?")
    assert "2.00" in book and "10.00" not in book, book
    earnings_multiple = _text(qa_client, "The share price is what multiple of earnings per share?")
    assert "10.00" in earnings_multiple and "2.00" not in earnings_multiple, earnings_multiple


def test_peer_paraphrased_metric_anchor_no_dump(qa_client: TestClient) -> None:
    """Paraphrased peer metric anchors one metric; unanchored clarifies."""
    peers = _text(
        qa_client,
        "Versus rival firms, is the bottom-line profit slice above the median?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "peer median Net margin is 10.0%" in peers, peers
    assert "Revenue growth" not in peers and "Gross margin" not in peers, peers
    urdu = _text(
        qa_client,
        "حتمی منافع کا حصہ ساتھی کمپنیوں کے وسط سے اوپر ہے یا نیچے؟",
        peer_company_ids=list(PEER_IDS),
    )
    assert "10.0%" in urdu, urdu
    unanchored = _text(qa_client, "Compare receivables with peers", peer_company_ids=list(PEER_IDS))
    assert "Revenue growth" not in unanchored and "peer median" not in unanchored, unanchored


def test_both_figures_and_difference(qa_client: TestClient) -> None:
    """Two figures compared numerically show both and their gap."""
    pair = _text(
        qa_client,
        "Operating cash inflow compared with year-end bank cash: show both and the gap.",
    )
    assert "$180" in pair and "$100" in pair and "$80" in pair, pair
    assert "Difference between" in pair, pair
    receivables = _text(qa_client, "Receivables versus cash in the bank, by how much?")
    assert "$120" in receivables and "$100" in receivables and "$20" in receivables, receivables


def test_after_capex_and_source_followups(qa_client: TestClient) -> None:
    """After-capex in an OCF thread is FCF; source names the actual
    filing after a value and the verified reference after a definition."""
    first = _ask(qa_client, "What was the operating cash flow?")
    assert "$180" in first["answer"]["answer_text"]
    conversation_id = first["conversation"]["conversation_id"]
    followup = _ask(qa_client, "And after capital spending?", conversation_id=conversation_id)
    text = followup["answer"]["answer_text"]
    assert "$120" in text and "$60" not in text, text
    value_source = _ask(
        qa_client, "Which source supports that figure?", conversation_id=conversation_id
    )
    source_text = value_source["answer"]["answer_text"]
    assert "filing" in source_text.lower() and "accn-stmt-2024-1" in source_text, source_text
    definition = qa_client.post("/api/v1/assistant/ask", json={"question": "What is net margin?"})
    assert definition.status_code == 200, definition.text
    definition_id = definition.json()["conversation"]["conversation_id"]
    reference = qa_client.post(
        "/api/v1/assistant/ask",
        json={"question": "Which source supports it?", "conversation_id": definition_id},
    )
    assert reference.status_code == 200, reference.text
    reference_text = reference.json()["answer"]["answer_text"]
    assert (
        "Net margin" in reference_text and "Securities and Exchange Commission" in reference_text
    ), reference_text


def test_urdu_ocf_receivables_and_roman_script_fresh(qa_client: TestClient) -> None:
    """Urdu OCF/receivables paraphrases resolve; Roman stays Roman."""
    ocf = _text(qa_client, "کاروبار چلانے سے کتنی نقدی بنی؟")
    assert "180" in ocf and "100" not in ocf, ocf
    receivables = _text(qa_client, "خریداروں کے ذمے کتنا ادھار ہے؟")
    assert "120" in receivables, receivables
    bare = _text(qa_client, "وصولیاں کتنی باقی ہیں؟")
    assert "120" in bare, bare
    roman = _text(qa_client, "grahakon se kitni wasooliyan baqi hain?")
    assert "$120" in roman, roman
    assert not any("\u0600" <= char <= "\u06ff" for char in roman), roman
    roman_dps = _text(qa_client, "dividend har share par kitna mila?")
    assert "$3" in roman_dps, roman_dps
    assert not any("\u0600" <= char <= "\u06ff" for char in roman_dps), roman_dps


def test_june_quarter_receivables_and_margin(qa_client: TestClient) -> None:
    """June quarter selects June (receivables 88, margin 5.0%), never
    December (receivables 120, margin 10.0%) or the annual figure."""
    for question in (
        "Receivables for the quarter ended June 2024?",
        "جون والی سہ ماہی میں وصولیاں کتنی تھیں؟",
        "June wali seh mahi mein wasooliyan kitni theen?",
    ):
        text = _text(qa_client, question)
        assert "$88" in text, (question, text)
        assert "$120" not in text, (question, text)
    for question in (
        "Net margin for the June-2024 quarter?",
        "جون والی سہ ماہی میں خالص منافع کی شرح کتنی تھی؟",
    ):
        text = _text(qa_client, question)
        assert "5.0%" in text, (question, text)
        assert "10.0%" not in text and "12.0%" not in text, (question, text)


def test_balance_lines_urdu_roman_fresh(qa_client: TestClient) -> None:
    """Balance-sheet lines in Urdu/Roman: cash resources on a date
    are the cash balance (100, not total assets 1500), goods held
    for sale are inventory (150, not revenue), and past profit
    kept inside is retained earnings (300, not net income 120)."""
    cases = (
        ("بیلنس شیٹ کی تاریخ پر نقد وسائل کتنے تھے؟", "100", "1,500"),
        ("Balance sheet ki tareekh par naqad wasail kitne thay?", "$100", "$1,500"),
        ("فروخت کے لیے رکھا ہوا مال کتنی مالیت کا ہے؟", "150", "1,000"),
        ("Bikri ke liye rakha hua maal kitni qeemat ka hai?", "$150", "$1,000"),
        ("گزشتہ منافع جو کمپنی کے اندر رہ گیا، وہ کتنا ہے؟", "300", "120"),
        ("Pichla munafa jo company ke andar reh gaya, woh kitna hai?", "$300", "$120"),
    )
    for question, expected, forbidden in cases:
        text = _text(qa_client, question)
        assert expected in text, (question, text)
        assert forbidden not in text, (question, text)


def test_arithmetic_operands_fcf_and_margins_fresh(qa_client: TestClient) -> None:
    """X-minus-Y arithmetic: operating inflow minus capital
    spending is FCF (120, never total assets), sales minus direct
    costs in dollars is gross profit (400, not 40.0%), and the
    same operands as a share/percent are the margins."""
    fcf = _text(
        qa_client,
        "Receipts from operations less outlay on long-lived plant gives what amount?",
    )
    assert "$120" in fcf and "$1,500" not in fcf, fcf
    gross_dollars = _text(qa_client, "Sales less direct making costs, in dollars, is what?")
    assert "$400" in gross_dollars and "40.0%" not in gross_dollars, gross_dollars
    gross_share = _text(
        qa_client,
        "Turnover minus cost of goods sold as a share of turnover is what percent?",
    )
    assert "40.0%" in gross_share and "$400" not in gross_share, gross_share
    net_share = _text(qa_client, "Revenue minus all expenses divided by revenue is what percent?")
    assert "12.0%" in net_share and "$120" not in net_share, net_share


def test_peer_trigger_only_explicit_companies_fresh(qa_client: TestClient) -> None:
    """Compared-with-sales is the own-company margin with no peer
    cohort invented; an explicit peer spread with peers supplied
    shows the labelled median/range."""
    for question in (
        "فروخت کے مقابلے میں حتمی منافع کا تناسب کیا ہے؟",
        "Farokht ke muqable mein aakhri munafe ka tanasub kya hai?",
        "Net profit compared with sales is what percent?",
    ):
        text = _text(qa_client, question)
        assert "12.0%" in text, (question, text)
        assert "peer median" not in text.lower(), (question, text)
        assert "ہم عصر" not in text, (question, text)
    spread = _text(
        qa_client,
        "How wide is the spread from lowest to highest peer net margin?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "peer median Net margin is 10.0%" in spread, spread
    assert "peer range minimum Net margin is 6.0%" in spread, spread
    assert "peer range maximum Net margin is 20.0%" in spread, spread


def test_cover_turnover_obligations_and_amounts_fresh(qa_client: TestClient) -> None:
    """Interest multiple is cover (10x), bare turnover is revenue,
    unqualified turnover ratio clarifies, obligations due within
    a year are current liabilities (250, not the 2.0x ratio), and
    liquid funds / uncollected buyer amounts / tax / interest
    amounts resolve to their lines."""
    cover = _text(qa_client, "Operating earnings are how many times the interest bill?")
    assert "10" in cover and "$200" not in cover, cover
    urdu_cover = _text(qa_client, "عملی منافع سود کے خرچ کا کتنا گنا ہے؟")
    assert "10" in urdu_cover, urdu_cover
    turnover = _text(qa_client, "Turnover for the year was how much?")
    assert "$1,000" in turnover, turnover
    ambiguous = _text(qa_client, "Turnover ratio kitna hai?")
    assert "calculated figure" in ambiguous, ambiguous
    obligations = _text(qa_client, "Amounts payable within the next twelve months total how much?")
    assert "$250" in obligations and "2.0" not in obligations, obligations
    roman_obligations = _text(qa_client, "Ek saal ke andar dene wale wajbat kitne hain?")
    assert "$250" in roman_obligations, roman_obligations
    ratio = _text(qa_client, "Can short-term assets cover bills due within a year, ratio?")
    assert "2.0" in ratio, ratio
    liquid = _text(qa_client, "How much in liquid funds does it hold?")
    assert "$100" in liquid and "$1,500" not in liquid, liquid
    uncollected = _text(qa_client, "Uncollected amounts from buyers total how much?")
    assert "$120" in uncollected, uncollected
    tax = _text(qa_client, "Income tax charged for the year was how much?")
    assert "$40" in tax, tax
    interest = _text(qa_client, "Interest cost for the year was how much?")
    assert "$20" in interest, interest


def test_negative_ocf_wording_and_profit_no_cash_ungated(qa_client: TestClient) -> None:
    """Operations consuming cash is the operating cash flow, and
    the profit-yet-no-cash mechanism answers with no company
    selected in EN/Urdu/Roman."""
    for question in (
        "Did day-to-day trading consume cash overall?",
        "Kya asal karobar ne naqdi kha li?",
        "کیا بنیادی کاروبار نے نقدی استعمال کر لی؟",
    ):
        text = _text(qa_client, question)
        assert "180" in text, (question, text)
        assert "$100" not in text, (question, text)
    for question in (
        "How can earnings be positive while the bank account is empty?",
        "Munafa hai lekin bank khaali hai, aisa kyun hota hai?",
        "منافع ہے لیکن بینک خالی ہے، ایسا کیوں ہوتا ہے؟",
    ):
        response = qa_client.post("/api/v1/assistant/ask", json={"question": question})
        assert response.status_code == 200, response.text
        text = response.json()["answer"]["answer_text"]
        assert "cash" in text.lower() or "نقد" in text, (question, text)
        assert "select a company" not in text.lower(), (question, text)


def test_conversation_minus_capex_bank_balance_and_switch_fresh(
    qa_client: TestClient,
) -> None:
    """Minus-capex in an OCF thread is FCF; bank balance resolves;
    switching company with the same bank-balance question answers
    the new company's cash, never the stale capex referent.
    Margin siblings swap by cost scope."""
    first = _ask(qa_client, "What was the operating cash flow?")
    conversation_id = first["conversation"]["conversation_id"]
    minus = _ask(qa_client, "Minus equipment spending?", conversation_id=conversation_id)
    text = minus["answer"]["answer_text"]
    assert "$120" in text and "$60" not in text, text
    bank = _ask(qa_client, "Bank balance instead?", conversation_id=conversation_id)
    bank_text = bank["answer"]["answer_text"]
    assert "$100" in bank_text, bank_text
    switched = _ask(
        qa_client,
        "Same bank-balance question for this company?",
        company_id=PEER_IDS[0],
        conversation_id=conversation_id,
    )
    switched_text = switched["answer"]["answer_text"]
    assert "$100" in switched_text, switched_text
    assert "Capital expenditure" not in switched_text, switched_text
    margin_first = _ask(qa_client, "What was the gross margin?")
    margin_id = margin_first["conversation"]["conversation_id"]
    after_all = _ask(qa_client, "And after all costs?", conversation_id=margin_id)
    assert "12.0%" in after_all["answer"]["answer_text"], after_all
    before_tax = _ask(qa_client, "Share before interest and tax?", conversation_id=margin_id)
    assert "20.0%" in before_tax["answer"]["answer_text"], before_tax


def test_june_quarter_fresh_phrasings(qa_client: TestClient) -> None:
    """June-quarter phrasings in any order/script select June
    (revenue 200, margin 5.0%, receivables 88), never December."""
    revenue = _text(qa_client, "2024 June quarter ki farokht kitni thi?")
    assert "$200" in revenue and "$300" not in revenue, revenue
    margin = _text(qa_client, "June-2024 quarter net margin?")
    assert "5.0%" in margin and "10.0%" not in margin, margin
    receivables = _text(qa_client, "2024 جون سہ ماہی میں وصولیاں کتنی تھیں؟")
    assert "$88" in receivables and "$120" not in receivables, receivables


def test_trading_cash_thrown_off_and_missing_flow_fresh(qa_client: TestClient) -> None:
    """Cash thrown/churned/yielded by trading is OCF (180), never
    the balance (100); with no cash-flow lines reported the same
    framing is not available, never the cash balance."""
    for question in (
        "How much cash did ordinary trading throw off in the year?",
        "Cash churned out by day-to-day business was how much?",
        "What cash did the core business yield during the year?",
        "Rozmarra tijarat ne kitni naqdi phenki?",
    ):
        text = _text(qa_client, question)
        assert "$180" in text, (question, text)
        assert "$100" not in text, (question, text)
    missing = _text(
        qa_client,
        "How much cash did ordinary trading throw off in the year?",
        company_id=NOCF_ID,
    )
    assert "not available" in missing.lower(), missing
    assert "$100" not in missing, missing
    legacy = _text(
        qa_client,
        "Cash thrown off by trading in the quarter ending December 2024?",
        company_id=LEGACY_ID,
    )
    assert "not available" in legacy.lower(), legacy
    assert "$77" not in legacy, legacy


def test_obligations_horizon_is_current_liabilities_fresh(qa_client: TestClient) -> None:
    """Obligation/bill nouns with a due horizon are current
    liabilities (250) with or without "how much", in EN/Urdu/
    Roman; only cover/ratio framing is the current ratio (2.0)."""
    for question in (
        "Obligations falling due in the next twelve months?",
        "Bills to be paid in the coming year total what?",
        "ایک سال میں ادا کرنے والے واجبات کتنے ہیں؟",
        "Barah mahinon mein dene wale wajbat kitne hain?",
        "Agle saal ada karne wale bill kitne hain?",
    ):
        text = _text(qa_client, question)
        assert "$250" in text, (question, text)
        assert "2.0" not in text, (question, text)
    ratio = _text(qa_client, "Can short-term assets cover bills due within a year, ratio?")
    assert "2.0" in ratio, ratio


def test_cents_per_sales_dollar_margin_fresh(qa_client: TestClient) -> None:
    """Per-unit-of-sales framing (cents, har dollar) is the net
    margin (12.0%), never net income or revenue."""
    for question in (
        "Final profit was how many cents in every dollar of sales?",
        "Bottom line per sales dollar, in cents?",
        "Farokht ke har dollar mein se aakhri munafa kitna bacha?",
        "فروخت کے ہر ڈالر میں حتمی منافع کتنا بچا؟",
    ):
        text = _text(qa_client, question)
        assert "12.0%" in text, (question, text)
        assert "$120" not in text and "$1,000" not in text, (question, text)


def test_days_sales_dues_clarifies_customer_dues_resolve_fresh(
    qa_client: TestClient,
) -> None:
    """No catalogue days-sales formula exists, so days-of-sales
    dues clarifies (never revenue/receivables); plain customer
    dues resolve to receivables for that exact quarter."""
    days = _text(qa_client, "Sales ke kitne din grahakon ke dues mein phanse hain?")
    assert "calculated figure" in days or "margin" in days, days
    assert "$1,000" not in days and "$120" not in days, days
    december = _text(qa_client, "Customer dues at the December 2024 quarter end?")
    assert "$120" in december, december
    june = _text(qa_client, "June quarter mein grahakon ke dues kitne thay?")
    assert "$88" in june and "$120" not in june, june


def test_peer_final_margins_spread_anchor_fresh(qa_client: TestClient) -> None:
    """Spread wording leading a plural qualified margin anchors
    that margin's peer cohort: final margins are net (median
    10.0%, range 6.0-20.0%), gross margins are gross."""
    final = _text(
        qa_client,
        "Lowest to highest spread across peer final margins?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "peer median Net margin is 10.0%" in final, final
    assert "peer range minimum Net margin is 6.0%" in final, final
    assert "peer range maximum Net margin is 20.0%" in final, final
    assert "Gross margin" not in final, final
    gross = _text(
        qa_client,
        "Spread across peer gross margins, lowest to highest?",
        peer_company_ids=list(PEER_IDS),
    )
    assert "Gross margin" in gross, gross
    assert "Net margin" not in gross, gross


def test_balance_lines_urdu_roman_variants_fresh(qa_client: TestClient) -> None:
    """Balance lines by meaning in Urdu/Roman variants: saman
    held for sale is inventory (150), naqd wasail on a date is
    cash (100), earlier-years profit kept with the company is
    retained (300), customer baqaya is receivables (120), and
    cash profit received per share is DPS (3), never EPS (12)."""
    cases = (
        ("Bikri ke liye rakha gaya saman kitni maliyat ka hai?", "$150", "$1,000"),
        ("فروخت کے لیے رکھا گیا سامان کتنی مالیت کا ہے؟", "150", "1,000"),
        ("Godam mein para stock kitna hai?", "$150", None),
        ("گودام میں پڑا اسٹاک کتنا ہے؟", "150", None),
        ("Balance sheet ki tareekh par naqd wasail kitne thay?", "$100", "$1,500"),
        ("Pichle barson ka munafa company ke paas raha, kitna hai?", "$300", "$120"),
        ("گزشتہ برسوں کا منافع کمپنی کے پاس رہا، کتنا ہے؟", "300", "120"),
        ("Grahakon ka baqaya saal ke aakhir mein kitna tha?", "$120", "$100"),
        ("گاہکوں نے سال کے آخر تک کتنا دینا تھا؟", "120", "100"),
        ("Har share par naqd munafa kitna mila?", "$3", "$12"),
        ("ہر حصے پر نقد منافع کتنا ملا؟", "3", "$12"),
        ("Liquid resources sitting in the bank total how much?", "$100", "$1,500"),
    )
    for question, expected, forbidden in cases:
        text = _text(qa_client, question)
        assert expected in text, (question, text)
        if forbidden is not None:
            assert forbidden not in text, (question, text)


def test_sales_minus_cogs_amount_urdu_roman_fresh(qa_client: TestClient) -> None:
    """Sales minus cost of goods sold asked as an amount is
    gross profit (400) in Urdu/Roman, never a COGS (600) plus
    revenue (1,000) dump; gross money left is the same line."""
    for question in (
        "فروخت میں سے فروخت شدہ اشیا کی لاگت نکالنے کے بعد کتنا بچا؟",
        "Farokht mein se maal ki laagat nikaal kar kitna bacha?",
        "Gross money left after direct costs, how much?",
        "Majmooi raqam kitni bachi?",
    ):
        text = _text(qa_client, question)
        assert "$400" in text or "400" in text, (question, text)
        assert "$600" not in text and "$1,000" not in text, (question, text)
        assert "40.0%" not in text, (question, text)


def test_fcf_after_machines_money_wording_fresh(qa_client: TestClient) -> None:
    """Money left after buying machines is free cash flow (120),
    with a money word or in a bare after-machines follow-up."""
    text = _text(qa_client, "Machines khareedne ke baad kitna paisa bacha?")
    assert "$120" in text and "$100" not in text, text
    first = _ask(qa_client, "What was the operating cash flow?")
    followup = _ask(
        qa_client,
        "After machines?",
        conversation_id=first["conversation"]["conversation_id"],
    )
    followup_text = followup["answer"]["answer_text"]
    assert "$120" in followup_text, followup_text


def test_source_followup_no_internal_code_fresh(qa_client: TestClient) -> None:
    """Source follow-up after a calculated figure names the
    figure and filing in plain words; no internal catalogue
    code appears in visible text."""
    first = _ask(qa_client, "What was the operating margin?")
    assert "20.0%" in first["answer"]["answer_text"], first
    source = _ask(
        qa_client,
        "Which source supports that figure?",
        conversation_id=first["conversation"]["conversation_id"],
    )
    text = source["answer"]["answer_text"]
    assert "Operating margin" in text, text
    assert "accn-stmt-2024-1" in text, text
    assert "MET-" not in text, text
