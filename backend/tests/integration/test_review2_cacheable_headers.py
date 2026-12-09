"""Review Round 2 (A2a) — m-P10: cacheable headers for immutable stored reads only.

Integration tests through the real FastAPI app with an Alembic-migrated
SQLite DB: a seeded company is validated, calculated, and reported, then
the stored-read GETs are checked for ETag/Last-Modified + revalidation,
while health, mutating, and error responses keep `no-store`.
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
from tests.unit.m3_analysis.example_inputs import (
    EXAMPLE_CURRENT,
    EXAMPLE_PRIOR,
    EXAMPLE_PRIOR2,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
COMPANY_ID = "sec:0000000001"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """TestClient over an Alembic-migrated SQLite DB with one validated company."""
    db_file = tmp_path / "review2_cache.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with testing_session() as db:
        db.add(MarketRow(code="US", name="United States", currency="USD"))
        db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
        db.add(
            CompanyRow(
                id=COMPANY_ID,
                name="Test Synthetic Corp",
                sector="Technology",
                market_code="US",
                fiscal_year_end_month=9,
                external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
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
        periods = (
            (date(2022, 9, 30), EXAMPLE_PRIOR2, "stmt-2022"),
            (date(2023, 9, 30), EXAMPLE_PRIOR, "stmt-2023"),
            (date(2024, 9, 30), EXAMPLE_CURRENT, "stmt-2024"),
        )
        for period_end, items, statement_id in periods:
            db.add(
                FinancialStatementRow(
                    id=statement_id,
                    company_id=COMPANY_ID,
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
        for trade_date, close in (
            (date(2022, 9, 30), Decimal("90")),
            (date(2023, 9, 29), Decimal("100")),
            (date(2024, 9, 27), Decimal("120")),
        ):
            db.add(
                PriceBarRow(
                    id=f"us:XNAS:TEST:{trade_date.isoformat()}:SYNTHETIC",
                    instrument_id="us:XNAS:TEST",
                    company_id=COMPANY_ID,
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
        db.commit()
        assert validate_company(db, COMPANY_ID).passed is True

    app = create_app()

    def override_get_db() -> Iterator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


def _persist_metrics_and_report(client: TestClient) -> str:
    """Calculate + persist metrics, risk, and a report; return the report id."""
    assert client.post(f"/api/v1/analysis/companies/{COMPANY_ID}").status_code == 201
    assert client.post(f"/api/v1/risk/companies/{COMPANY_ID}").status_code == 201
    built = client.post(f"/api/v1/evidence/companies/{COMPANY_ID}")
    assert built.status_code == 201
    return str(built.json()["report"]["report_id"])


def test_latest_metrics_read_is_cacheable_and_revalidates(client: TestClient) -> None:
    """m-P10: the latest-metrics read sends ETag/Last-Modified and answers 304."""
    _persist_metrics_and_report(client)
    first = client.get(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert first.status_code == 200
    assert first.headers["Cache-Control"] == "public, max-age=0, must-revalidate"
    assert first.headers["ETag"].startswith('"')
    assert "Last-Modified" in first.headers
    assert first.headers["X-Request-Id"]

    again = client.get(
        f"/api/v1/analysis/companies/{COMPANY_ID}",
        headers={"If-None-Match": first.headers["ETag"]},
    )
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["ETag"] == first.headers["ETag"]

    changed = client.get(
        f"/api/v1/analysis/companies/{COMPANY_ID}",
        headers={"If-None-Match": '"does-not-match"'},
    )
    assert changed.status_code == 200
    assert changed.json() == first.json()


def test_latest_report_and_figure_evidence_reads_are_cacheable(
    client: TestClient,
) -> None:
    """m-P10: the latest-report and figure-evidence reads are cacheable too."""
    report_id = _persist_metrics_and_report(client)
    report = client.get(f"/api/v1/evidence/companies/{COMPANY_ID}")
    assert report.status_code == 200
    assert report.headers["Cache-Control"] == "public, max-age=0, must-revalidate"
    assert report.headers["ETag"].startswith('"')
    assert "Last-Modified" in report.headers

    figure = client.get(
        f"/api/v1/evidence/companies/{COMPANY_ID}/reports/{report_id}"
        "/figures/metric:MET-005:2024-09-30"
    )
    assert figure.status_code == 200
    assert figure.headers["Cache-Control"] == "public, max-age=0, must-revalidate"
    assert figure.headers["ETag"].startswith('"')


def test_health_mutating_and_error_responses_keep_no_store(client: TestClient) -> None:
    """m-P10: non-immutable responses keep `Cache-Control: no-store`."""
    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers["Cache-Control"] == "no-store"
    assert "ETag" not in health.headers

    created = client.post(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert created.status_code == 201
    assert created.headers["Cache-Control"] == "no-store"
    assert "ETag" not in created.headers

    missing = client.get("/api/v1/analysis/companies/no-such-company")
    assert missing.status_code == 404
    assert missing.headers["Cache-Control"] == "no-store"
    assert "ETag" not in missing.headers
