# m7_explain_verify — integration tests: explain a real report and finding end
# to end from seeded TEST data through the fake adapter (FR-11, FR-13, FR-22).

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.assistant import ExplanationStatement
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
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m7_explain_verify.adapters.fake_llm_adapter import FakeLlmAdapter
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmDraft
from tests.unit.m3_analysis.example_inputs import EXAMPLE_CURRENT, EXAMPLE_PRIOR

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
TARGET_ID = "sec:0000000001"
NOSTMT_ID = "sec:0000000005"
RUNS_NONE_ID = "sec:0000000006"


@pytest.fixture
def m7_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide an Alembic-migrated SQLite DB and TestClient for M7 flow tests."""
    db_file = tmp_path / "m7_explain_verify_integration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    # No LLM keys: the HTTP path must answer with the deterministic
    # fallback, never a fake draft and never a real provider call.
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "groq_api_key", SecretStr(""))

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")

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
    with TestClient(app) as client:
        yield client, testing_session
    engine.dispose()


def _seed_company(db: Session, company_id: str, *, with_statements: bool = True) -> None:
    """Seed one TEST company with annual statements and price bars."""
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
        return
    for period_end, items, statement_id in (
        (date(2023, 9, 30), EXAMPLE_PRIOR, "stmt-2023"),
        (date(2024, 9, 30), EXAMPLE_CURRENT, "stmt-2024"),
    ):
        db.add(
            FinancialStatementRow(
                id=f"{statement_id}-{company_id[-1]}",
                company_id=company_id,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-{statement_id}-{company_id[-1]}",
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
                id=f"us:XNAS:TEST{company_id[-1]}:{trade_date.isoformat()}:SYNTHETIC",
                instrument_id=f"us:XNAS:TEST{company_id[-1]}",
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
    """Seed the market, exchange, and TEST companies; validate the stated ones."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    _seed_company(db, TARGET_ID)
    _seed_company(db, NOSTMT_ID, with_statements=False)
    _seed_company(db, RUNS_NONE_ID)
    db.commit()
    for company_id in (TARGET_ID, RUNS_NONE_ID):
        report = validate_company(db, company_id)
        assert report.passed is True
    calculate_and_persist_metrics(db, TARGET_ID)
    evaluate_and_persist_rules(db, TARGET_ID)


def test_explain_finding_end_to_end(
    m7_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A finding explanation verifies end to end and carries the notice key (M7-01)."""
    client, testing_session = m7_env
    with testing_session() as db:
        _seed_all(db)
    response = client.post(f"/api/v1/explain/companies/{TARGET_ID}/findings/RULE-001")
    assert response.status_code == 200, response.text
    assert response.headers["X-Request-Id"]
    body = response.json()
    # No provider keys configured: honest deterministic fallback.
    assert body["mode"] == "deterministic_fallback"
    # D103 thresholds are active (project-defined): RULE-001 is judged
    # and the seed raises no finding.
    assert "did not raise a finding" in body["answer_text"]
    assert "RULE-001" not in body["answer_text"]
    assert body["notice_key"] == "app.educationalNotice"
    assert body["cited_evidence"]
    assert body["claims"] == []


def test_explain_report_end_to_end(
    m7_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A report explanation verifies its metric numbers end to end (M7-01)."""
    client, testing_session = m7_env
    with testing_session() as db:
        _seed_all(db)
    response = client.post(f"/api/v1/explain/companies/{TARGET_ID}/reports")
    assert response.status_code == 200, response.text
    body = response.json()
    # No provider keys configured: honest deterministic fallback.
    assert body["mode"] == "deterministic_fallback"
    # Target net margin: 120 / 1000 = 0.12, shown as 12.0% in the
    # plain company summary fallback.
    assert "plain summary of the latest figures" in body["answer_text"]
    assert "Net margin was 12.0%." in body["answer_text"]
    assert body["claims"] == []


def test_tampered_explanation_falls_back(
    m7_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A tampered draft falls back to the deterministic template (M7-03)."""
    _client, testing_session = m7_env
    with testing_session() as db:
        _seed_all(db)
        tampered = FakeLlmAdapter(
            draft_override=LlmDraft(
                statements=[
                    ExplanationStatement(
                        kind="number",
                        text="Net margin is 0.99.",
                        value="0.99",
                        evidence_index=0,
                    )
                ]
            )
        )
        explanation = m7_api.explain_finding(db, TARGET_ID, "RULE-001", adapter=tampered)
    assert explanation.mode == "deterministic_fallback"
    assert "0.99" not in explanation.answer_text
    assert "did not raise a finding" in explanation.answer_text
    assert "RULE-001" not in explanation.answer_text
    assert explanation.claims[0].supported is False


def test_verify_endpoint_blocks_a_tampered_number(
    m7_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """POST /verify blocks a number with no matching evidence (M7-02, M7-06)."""
    client, testing_session = m7_env
    with testing_session() as db:
        _seed_all(db)
    evidence = {
        "source": "SEC_EDGAR",
        "filing_or_field": "accn-2024",
        "formula": "net_income / revenue",
        "inputs": {},
        "timestamp": "2024-10-15T00:00:00Z",
        "version": "1.0.0",
        "result": "0.120000",
        "output_label": "system_calculated",
    }
    response = client.post(
        "/api/v1/explain/verify",
        json={
            "statements": [
                {
                    "kind": "number",
                    "text": "Net margin is 0.99.",
                    "value": "0.99",
                    "evidence_index": 0,
                }
            ],
            "evidence": [evidence],
            "findings": [],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "deterministic_fallback"
    assert "0.12" in body["answer_text"]
    assert "0.99" not in body["answer_text"]
    assert body["claims"][0]["supported"] is False


def test_scope_decline_over_http(
    m7_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """An advice question is declined over HTTP (M7-04)."""
    client, testing_session = m7_env
    with testing_session() as db:
        _seed_all(db)
    response = client.post(
        f"/api/v1/explain/companies/{TARGET_ID}/reports",
        json={"question": "Should I buy this company?"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "scope_declined"
    assert "buy, sell or hold advice" in body["answer_text"]


def test_explain_fail_closed_over_http(
    m7_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Unknown company 404, no validated data 422, unknown rule 404 (M7-08)."""
    client, testing_session = m7_env
    with testing_session() as db:
        _seed_all(db)
    response = client.post("/api/v1/explain/companies/no-such-company/reports")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
    response = client.post(f"/api/v1/explain/companies/{NOSTMT_ID}/reports")
    assert response.status_code == 422
    assert response.json()["error"] == "insufficient_data"
    response = client.post(f"/api/v1/explain/companies/{TARGET_ID}/findings/RULE-999")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"


def test_explain_report_with_no_runs_falls_back(
    m7_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A validated company with no runs gets the empty fallback, never a guess (M7-03)."""
    client, testing_session = m7_env
    with testing_session() as db:
        _seed_all(db)
    response = client.post(f"/api/v1/explain/companies/{RUNS_NONE_ID}/reports")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "deterministic_fallback"
    assert "No computed figures" in body["answer_text"]
