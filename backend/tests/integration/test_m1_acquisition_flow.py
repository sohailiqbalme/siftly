"""Offline integration tests for M1 search, idempotent ingestion, multi-sector, and API."""

from collections.abc import Generator
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.canonical import PriceBar
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m1_acquisition.adapters.fake_market_data_source import FakeMarketDataSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.api import get_market_data_source, override_edgar_client
from app.modules.m2_validation.models import (
    CompanyRow,
    FinancialStatementRow,
    InstrumentRow,
    PriceBarRow,
)
from tests.fixtures.edgar_synthetic_fixtures import (
    SYNTHETIC_DIRECTORY_PAYLOAD,
    make_synthetic_company_facts,
    make_synthetic_submissions,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _make_mock_edgar_client() -> SecEdgarClient:
    submissions_by_cik = {
        "0000000001": make_synthetic_submissions(
            name="Test Synthetic Tech Corp",
            sic_description="Technology",
            fiscal_year_end="0930",
            recent_filings=[
                ("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010"),
                ("10-Q", "2026-07-30", "2026-06-30", "0000000001-26-000007"),
            ],
            tickers=["TEST"],
            exchanges=["Nasdaq"],
        ),
        "0000000002": make_synthetic_submissions(
            name="Test Synthetic Bank Corp",
            sic_description="Financials",
            fiscal_year_end="1231",
            recent_filings=[
                ("10-K", "2026-02-20", "2025-12-31", "0000000002-26-000001"),
            ],
            tickers=["TSTB"],
            exchanges=["NYSE"],
        ),
    }
    facts_by_cik = {
        "0000000001": make_synthetic_company_facts(
            revenue_facts=[
                ("0000000001-26-000010", "2026-09-30", "2500.50"),
                ("0000000001-26-000007", "2026-06-30", "620.25"),
            ],
            net_income_facts=[("0000000001-26-000010", "2026-09-30", "400.10")],
            assets_facts=[("0000000001-26-000010", "2026-09-30", "5000.00")],
            equity_facts=[("0000000001-26-000010", "2026-09-30", "3100.00")],
            ocf_facts=[("0000000001-26-000010", "2026-09-30", "480.00")],
        ),
        "0000000002": make_synthetic_company_facts(
            revenue_facts=[("0000000002-26-000001", "2025-12-31", "1800.00")],
            net_income_facts=[("0000000002-26-000001", "2025-12-31", "310.00")],
            assets_facts=[("0000000002-26-000001", "2025-12-31", "95000.00")],
            equity_facts=[("0000000002-26-000001", "2025-12-31", "9500.00")],
            ocf_facts=[("0000000002-26-000001", "2025-12-31", "520.00")],
        ),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("company_tickers.json"):
            return httpx.Response(200, json=SYNTHETIC_DIRECTORY_PAYLOAD)
        for cik, payload in submissions_by_cik.items():
            if f"CIK{cik}.json" in url and "/submissions/" in url:
                return httpx.Response(200, json=payload)
        for cik, payload in facts_by_cik.items():
            if f"CIK{cik}.json" in url and "/companyfacts/" in url:
                return httpx.Response(200, json=payload)
        return httpx.Response(404, json={"error": "not found"})

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    return SecEdgarClient(
        user_agent="FYP-F-23-020 test@example.com",
        http_client=http_client,
        sleep_fn=lambda _s: None,
    )


@pytest.fixture
def m1_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """Isolated Alembic DB + FastAPI TestClient wired with offline EDGAR and FakePrice adapters."""
    db_file = tmp_path / "m1_integration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    edgar = _make_mock_edgar_client()
    fake_prices = FakeMarketDataSource(
        {
            "TEST": [
                PriceBar(
                    instrument_id="us:XNAS:TEST",
                    company_id="sec:0000000001",
                    trade_date=date(2026, 12, 4),
                    currency="USD",
                    open=Decimal("50.0000"),
                    high=Decimal("52.2500"),
                    low=Decimal("49.7500"),
                    close=Decimal("51.5000"),
                    volume=2500,
                    provider="FAKE_TEST_PROVIDER",
                )
            ]
        }
    )

    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    # M28: the EDGAR client is wired through override_edgar_client, not a
    # FastAPI dependency override, so the test exercises the production path.
    override_edgar_client(edgar)
    app.dependency_overrides[get_market_data_source] = lambda: fake_prices

    with TestClient(app) as client:
        yield client, testing_session

    override_edgar_client(None)
    edgar.close()
    engine.dispose()


def test_search_candidates_ingest_idempotency_and_multi_sector(
    m1_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Search, candidate config, multi-sector ingestion, and idempotent re-run all pass."""
    client, testing_session = m1_env

    # 1. Proposed 30-company / 5-sector candidate config (ADR-0010)
    cand_res = client.get("/api/v1/acquisition/companies/candidates")
    assert cand_res.status_code == 200
    assert cand_res.json()["status"] == "proposed"
    assert len(cand_res.json()["sectors"]) == 5
    total_candidates = sum(len(v) for v in cand_res.json()["sectors"].values())
    assert total_candidates == 30

    # 2. Search by ticker & name (FR-1): exact ticker "TEST" ranks first, name query narrows to 1
    search_res = client.get("/api/v1/acquisition/companies/search", params={"q": "TEST"})
    assert search_res.status_code == 200
    assert len(search_res.json()["companies"]) == 3
    assert search_res.json()["companies"][0]["name"] == "Test Synthetic Tech Corp"
    bank_search = client.get("/api/v1/acquisition/companies/search", params={"q": "Synthetic Bank"})
    assert bank_search.status_code == 200
    assert [c["company_id"] for c in bank_search.json()["companies"]] == ["sec:0000000002"]

    # 3. First ingestion for TEST (September fiscal year-end)
    ingest1 = client.post("/api/v1/acquisition/ingest", json={"ticker": "TEST"})
    assert ingest1.status_code == 200
    body1 = ingest1.json()
    assert body1["company"]["fiscal_year_end_month"] == 9
    assert body1["statements_ingested"] == 2
    assert body1["statements_skipped_duplicate"] == 0
    assert body1["price_bars_ingested"] == 1
    assert body1["data_quality"]["passed"] is True

    # 4. Idempotent re-run produces zero duplicate rows
    ingest2 = client.post("/api/v1/acquisition/ingest", json={"ticker": "TEST"})
    assert ingest2.status_code == 200
    body2 = ingest2.json()
    assert body2["statements_ingested"] == 0
    assert body2["statements_skipped_duplicate"] == 2
    assert body2["price_bars_ingested"] == 0
    assert body2["price_bars_skipped_duplicate"] == 1

    # 5. Second sector / financial firm (TSTB, December fiscal year-end, no prices)
    ingest_bank = client.post("/api/v1/acquisition/ingest", json={"ticker": "TSTB"})
    assert ingest_bank.status_code == 200
    assert ingest_bank.json()["company"]["fiscal_year_end_month"] == 12
    assert "price_bars" in ingest_bank.json()["data_quality"]["missing_inputs"]

    # 6. Read stored statements with Decimal string items and UTC filed_at
    stmts_res = client.get("/api/v1/acquisition/companies/sec:0000000001/statements")
    assert stmts_res.status_code == 200
    assert len(stmts_res.json()["statements"]) == 2
    assert stmts_res.json()["statements"][0]["items"]["revenue"] == "2500.50"

    with testing_session() as db:
        assert db.scalar(select(func.count()).select_from(CompanyRow)) == 2
        assert db.scalar(select(func.count()).select_from(InstrumentRow)) == 2
        assert db.scalar(select(func.count()).select_from(FinancialStatementRow)) == 3
        assert db.scalar(select(func.count()).select_from(PriceBarRow)) == 1
        bar = db.scalars(select(PriceBarRow)).one()
        assert isinstance(bar.close, Decimal)
        assert bar.close == Decimal("51.5000")


def test_ingest_unknown_ticker_returns_standard_404_error(
    m1_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """T27: ingest of an unknown ticker surfaces AcquisitionDomainError as a standard 404 body."""
    client, _testing_session = m1_env

    response = client.post("/api/v1/acquisition/ingest", json={"ticker": "NOPE"})

    assert response.status_code == 404
    body = response.json()
    assert body["error"] == "not_found"
    assert body["message"]
    assert body["message_ur"]
    assert body["request_id"] == response.headers["X-Request-Id"]
