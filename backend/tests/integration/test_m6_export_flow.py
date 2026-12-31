# m6_evidence — integration tests: evidence bundle export (T7, FR-22).
"""Export endpoints over a migrated SQLite DB with synthetic TEST data.

Auth posture: login required (saved-analysis rule). The bundle is
company-level and contains no user data, so a second logged-in user
exports the same figures and neither user's identity appears.
"""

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
from tests.unit.m3_analysis.example_inputs import EXAMPLE_CURRENT, EXAMPLE_PRIOR

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
COMPANY_ID = "sec:0000000001"
OTHER_ID = "sec:0000000002"
SYNTHETIC_CLOSE = Decimal("987.65")


@pytest.fixture
def export_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Alembic-migrated SQLite DB + TestClient for export flow tests."""
    db_url = f"sqlite:///{tmp_path / 'm6_export_integration.db'}"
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
    with TestClient(app) as client:
        yield client, testing_session
    engine.dispose()


def _seed(db: Session) -> str:
    """Seed one synthetic TEST company, run the pipeline, return report id."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    for company_id, ticker in ((COMPANY_ID, "TEST"), (OTHER_ID, "TEST2")):
        db.add(
            CompanyRow(
                id=company_id,
                name="Test Synthetic Corp",
                sector="Technology",
                market_code="US",
                fiscal_year_end_month=9,
                external_ids={"ticker": ticker},
            )
        )
    db.add(
        InstrumentRow(
            id="us:XNAS:TEST",
            company_id=COMPANY_ID,
            ticker="TEST",
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    for period_end, items in (
        (date(2023, 9, 30), EXAMPLE_PRIOR),
        (date(2024, 9, 30), EXAMPLE_CURRENT),
    ):
        db.add(
            FinancialStatementRow(
                id=f"stmt-{period_end.year}",
                company_id=COMPANY_ID,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-test-{period_end.year}",
                filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
                items={key: str(value) for key, value in items.items()},
            )
        )
    db.add(
        PriceBarRow(
            id="us:XNAS:TEST:2024-09-27:synthetic",
            instrument_id="us:XNAS:TEST",
            company_id=COMPANY_ID,
            trade_date=date(2024, 9, 27),
            currency="USD",
            open=SYNTHETIC_CLOSE,
            high=SYNTHETIC_CLOSE,
            low=SYNTHETIC_CLOSE,
            close=SYNTHETIC_CLOSE,
            volume=1000,
            provider="synthetic_test_provider",
        )
    )
    db.commit()
    assert validate_company(db, COMPANY_ID, reference_date=date(2024, 10, 20)).passed is True
    calculate_and_persist_metrics(db, COMPANY_ID)
    evaluate_and_persist_rules(db, COMPANY_ID)
    return COMPANY_ID


def _build_report(client: TestClient) -> str:
    response = client.post(f"/api/v1/evidence/companies/{COMPANY_ID}")
    assert response.status_code == 201, response.text
    return str(response.json()["report"]["report_id"])


def _register_and_login(client: TestClient, email: str) -> None:
    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "test-password-123", "name": "Test User"},
    )
    assert register.status_code in (200, 201), register.text
    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "test-password-123"}
    )
    assert login.status_code == 200, login.text


def test_export_requires_login_and_never_leaks_close_or_user(
    export_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """401 logged out; JSON+CSV downloads logged in; no close, no user data."""
    client, testing_session = export_env
    with testing_session() as db:
        _seed(db)
    report_id = _build_report(client)
    base = f"/api/v1/evidence/companies/{COMPANY_ID}/reports/{report_id}"

    assert client.get(f"{base}/export.json").status_code == 401
    assert client.get(f"{base}/export.csv").status_code == 401
    assert client.get(f"{base}/export.pdf").status_code == 401
    assert client.get(f"{base}/export.xlsx").status_code == 401

    _register_and_login(client, "user-a@example.com")
    response = client.get(f"{base}/export.json")
    assert response.status_code == 200, response.text
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["content-disposition"].endswith('.json"')
    bundle = response.json()
    assert bundle["report_id"] == report_id
    assert bundle["company"]["company_id"] == COMPANY_ID
    assert bundle["metrics"], "bundle must carry figures"
    assert bundle["findings"], "bundle must carry rule findings"
    assert bundle["validation"]["data_quality"]["passed"] is True
    assert str(SYNTHETIC_CLOSE) not in response.text
    assert "user-a@example.com" not in response.text
    pe = next(
        m
        for m in bundle["metrics"]
        if m["metric_id"] == "MET-020" and m["period_end"] == "2024-09-30"
    )
    assert pe["price_provenance"]["provider"] == "synthetic_test_provider"
    assert [i["value"] for i in pe["inputs"] if i["name"] == "share_price"] == ["withheld"]

    csv_response = client.get(f"{base}/export.csv")
    assert csv_response.status_code == 200, csv_response.text
    assert csv_response.headers["content-type"].startswith("text/csv")
    # UTF-8 BOM first so spreadsheet apps open Urdu titles correctly.
    assert csv_response.text.startswith("\ufeffsection,name,period_end,")
    assert "MET-005" not in csv_response.text  # internal codes never download
    assert str(SYNTHETIC_CLOSE) not in csv_response.text

    pdf_response = client.get(f"{base}/export.pdf")
    assert pdf_response.status_code == 200, pdf_response.text
    assert pdf_response.headers["content-type"].startswith("application/pdf")
    assert pdf_response.content.startswith(b"%PDF-")
    assert str(SYNTHETIC_CLOSE).encode() not in pdf_response.content

    xlsx_response = client.get(f"{base}/export.xlsx?language=ur")
    assert xlsx_response.status_code == 200, xlsx_response.text
    assert "spreadsheetml.sheet" in xlsx_response.headers["content-type"]
    assert xlsx_response.content.startswith(b"PK")
    assert str(SYNTHETIC_CLOSE).encode() not in xlsx_response.content

    # A report id under another company is a plain 404, never a leak.
    wrong = client.get(f"/api/v1/evidence/companies/{OTHER_ID}/reports/{report_id}/export.json")
    assert wrong.status_code == 404
    missing = client.get(f"/api/v1/evidence/companies/{COMPANY_ID}/reports/nope/export.json")
    assert missing.status_code == 404

    # A second user exports the same company figures; no identity inside.
    client.post("/api/v1/auth/logout")
    _register_and_login(client, "user-b@example.com")
    again = client.get(f"{base}/export.json")
    assert again.status_code == 200
    assert "user-a@example.com" not in again.text
    assert "user-b@example.com" not in again.text
    assert again.json()["metrics"] == bundle["metrics"]
