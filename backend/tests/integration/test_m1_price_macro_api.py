"""Offline integration tests: latest-price + macro endpoints, ingest fail-closed.

A provider failure must not crash ingestion (statements still land, flag
PRICE_PROVIDER_UNAVAILABLE), adapter placeholder ids must be rewritten, the
price endpoint 404s honestly with no stored bar, and /macro serves the spec
shape with per-indicator unavailable entries.
"""

from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.canonical import Company, Instrument, PriceBar
from app.contracts.macro import MacroIndicator, MacroSnapshot, MacroUnavailable
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m1_acquisition import repository
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.api import override_macro_source
from app.modules.m1_acquisition.domain.acquisition_service import ingest_company
from app.modules.m1_acquisition.domain.errors import ProviderFetchError
from tests.fixtures.edgar_synthetic_fixtures import (
    SYNTHETIC_DIRECTORY_PAYLOAD,
    make_synthetic_company_facts,
    make_synthetic_submissions,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
RETRIEVED = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)


@pytest.fixture
def m1_sessionmaker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[sessionmaker[Session], None, None]:
    """Alembic-migrated SQLite sessionmaker for price/macro API tests."""
    db_file = tmp_path / "m1_price_macro.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    yield sessionmaker(bind=engine, autoflush=False, autocommit=False)
    engine.dispose()


def _make_client(
    testing_session: sessionmaker[Session],
) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client


def _seed_company_with_bars(db: Session) -> None:
    repository.ensure_market_and_exchange(
        db,
        market_code="US",
        market_name="United States",
        currency="USD",
        exchange_mic="XNAS",
        exchange_name="NASDAQ",
    )
    repository.upsert_company(
        db,
        Company(
            company_id="sec:0000000001",
            name="Test Synthetic Tech Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
        ),
    )
    instrument_id = repository.upsert_instrument(
        db,
        Instrument(
            instrument_id="us:XNAS:TEST",
            company_id="sec:0000000001",
            ticker="TEST",
            exchange_mic="XNAS",
            currency="USD",
        ),
    )

    def bar(trade_date: date, close: str) -> PriceBar:
        return PriceBar(
            instrument_id=instrument_id,
            company_id="sec:0000000001",
            trade_date=trade_date,
            currency="USD",
            open=Decimal(close),
            high=Decimal(close),
            low=Decimal(close),
            close=Decimal(close),
            volume=1000,
            provider="twelve_data",
        )

    repository.upsert_price_bars(
        db,
        [bar(date(2026, 12, 10), "50.2500"), bar(date(2026, 12, 11), "51.5000")],
        instrument_id,
    )
    _mark_bars_validated(db, instrument_id, [date(2026, 12, 10), date(2026, 12, 11)])
    db.commit()


def _mark_bars_validated(db: Session, instrument_id: str, trade_dates: list[date]) -> None:
    """Insert passing M2 validation outcomes for seeded bars (as M2 would)."""
    import sqlalchemy as sa

    tables = repository._get_tables(db)
    runs = sa.Table("validation_runs", sa.MetaData(), autoload_with=db.get_bind())
    statuses = tables["record_validation_statuses"]
    db.execute(
        runs.insert().values(
            id="run-test-1",
            company_id="sec:0000000001",
            passed=True,
            flags_count=0,
            report_json={},
            validated_at=RETRIEVED,
        )
    )
    for trade_date in trade_dates:
        db.execute(
            statuses.insert().values(
                id=f"status-{trade_date.isoformat()}",
                run_id="run-test-1",
                company_id="sec:0000000001",
                record_type="price_bar",
                record_id=f"{instrument_id}:{trade_date.isoformat()}:twelve_data:unknown",
                is_valid=True,
                flags_json=[],
                validated_at=RETRIEVED,
            )
        )


def test_latest_price_endpoint_returns_as_of_labelling_without_close_and_404s(
    m1_sessionmaker: sessionmaker[Session],
) -> None:
    with m1_sessionmaker() as db:
        _seed_company_with_bars(db)
    for client in _make_client(m1_sessionmaker):
        response = client.get("/api/v1/acquisition/companies/sec:0000000001/price")
        assert response.status_code == 200
        body = response.json()
        assert body["company_id"] == "sec:0000000001"
        assert body["ticker"] == "TEST"
        assert "close" not in body  # raw close is never publicly displayed
        assert body["trade_date"] == "2026-12-11"
        assert body["provider"] == "twelve_data"
        assert body["currency"] == "USD"
        assert body["exchange_mic"] == "XNAS"
        assert body["market_code"] == "US"
        assert body["staleness_label"] in ("fresh", "stale")
        assert body["is_stale"] == (body["staleness_label"] == "stale")

        missing = client.get("/api/v1/acquisition/companies/sec:9999999999/price")
        assert missing.status_code == 404
        error_body = missing.json()
        assert error_body["error"] == "not_found"
        assert error_body["message"]
        assert error_body["message_ur"]
        assert error_body["request_id"] == missing.headers["X-Request-Id"]


class _StubMacroSource:
    @property
    def source_name(self) -> str:
        return "BLS"

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        return ("cpi_yoy",)

    @property
    def market_code(self) -> str:
        return "US"

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        return MacroSnapshot(
            indicators=[
                MacroIndicator(
                    id="cpi_yoy",
                    source="BLS",
                    value="3.13",
                    unit="percent",
                    period="2026-10",
                    observed_on=date(2026, 10, 31),
                    retrieved_at=retrieved_at,
                    derived=True,
                )
            ],
            unavailable=[
                MacroUnavailable(id="cpi_yoy", source="BLS", reason_code="duplicate_series")
            ],
        )


def test_macro_endpoint_serves_spec_shape_with_unavailable_filled(
    m1_sessionmaker: sessionmaker[Session],
) -> None:
    override_macro_source(_StubMacroSource())
    try:
        for client in _make_client(m1_sessionmaker):
            response = client.get("/api/v1/acquisition/macro")
            assert response.status_code == 200
            body = response.json()
            assert body["market_code"] == "US"
            assert body["retrieved_on"] == body["retrieved_at"][:10]
            assert body["attributions"], "agency attribution must be present"
            indicator = body["indicators"][0]
            assert indicator["id"] == "cpi_yoy"
            assert indicator["source"] == "BLS"
            assert indicator["value"] == "3.13"
            assert indicator["unit"] == "percent"
            assert indicator["period"] == "2026-10"
            assert indicator["observed_on"] == "2026-10-31"
            assert indicator["derived"] is True
            assert indicator["market_code"] == "US"
            assert indicator["retrieved_on"] == indicator["retrieved_at"][:10]
            assert "Bureau of Labor Statistics" in indicator["attribution"]
            assert indicator["disclaimer"]
            assert all("reason" not in entry for entry in body["unavailable"])
            assert all(entry["reason_code"] for entry in body["unavailable"])
            unavailable_ids = [entry["id"] for entry in body["unavailable"]]
            assert "cpi_yoy" not in unavailable_ids
            assert "treasury_2y" in unavailable_ids
            assert "real_gdp_growth" in unavailable_ids
            assert len(unavailable_ids) == 8
    finally:
        override_macro_source(None)


def _make_mock_edgar_client() -> SecEdgarClient:
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
        tickers=["TEST"],
        exchanges=["Nasdaq"],
    )
    facts = make_synthetic_company_facts(
        revenue_facts=[("0000000001-26-000010", "2026-09-30", "2500.50")],
        net_income_facts=[("0000000001-26-000010", "2026-09-30", "400.10")],
        assets_facts=[("0000000001-26-000010", "2026-09-30", "5000.00")],
        equity_facts=[("0000000001-26-000010", "2026-09-30", "3100.00")],
        ocf_facts=[("0000000001-26-000010", "2026-09-30", "480.00")],
    )

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("company_tickers.json"):
            return httpx.Response(200, json=SYNTHETIC_DIRECTORY_PAYLOAD)
        if "/submissions/" in url:
            return httpx.Response(200, json=submissions)
        if "/companyfacts/" in url:
            return httpx.Response(200, json=facts)
        return httpx.Response(404, json={"error": "not found"})

    return SecEdgarClient(
        user_agent="FYP-F-23-020 test@example.com",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep_fn=lambda _s: None,
    )


class _RaisingPriceSource:
    @property
    def provider_name(self) -> str:
        return "twelve_data"

    @property
    def licence_tier_note(self) -> str:
        return "test"

    def health_check(self) -> bool:
        return True

    def fetch_daily_prices(
        self,
        symbol: str,
        market_code: str,
        start_date: date,
        end_date: date,
        *,
        expected_currency: str,
        expected_exchange_mic: str | None = None,
    ) -> list[PriceBar]:
        del symbol, market_code, start_date, end_date, expected_currency, expected_exchange_mic
        raise ProviderFetchError("twelve_data", "request failed (HTTP 429)")


class _PlaceholderPriceSource:
    """Mimics a real adapter: bars carry placeholder ids ingest must rewrite."""

    @property
    def provider_name(self) -> str:
        return "massive"

    @property
    def licence_tier_note(self) -> str:
        return "test"

    def health_check(self) -> bool:
        return True

    def fetch_daily_prices(
        self,
        symbol: str,
        market_code: str,
        start_date: date,
        end_date: date,
        *,
        expected_currency: str,
        expected_exchange_mic: str | None = None,
    ) -> list[PriceBar]:
        del start_date, end_date
        return [
            PriceBar(
                instrument_id=f"unresolved:{symbol}",
                company_id="unresolved",
                trade_date=date(2026, 12, 11),
                currency=expected_currency,
                open=Decimal("51.0000"),
                high=Decimal("52.2500"),
                low=Decimal("50.7500"),
                close=Decimal("51.5000"),
                volume=2500,
                provider="massive",
                adjustment="unadjusted",
                symbol=symbol,
                exchange_mic=expected_exchange_mic,
                market_code=market_code,
            )
        ]


def test_ingest_provider_failure_flags_and_statements_still_ingest(
    m1_sessionmaker: sessionmaker[Session],
) -> None:
    with m1_sessionmaker() as db:
        outcome = ingest_company(
            db,
            ticker="TEST",
            edgar_client=_make_mock_edgar_client(),
            price_source=_RaisingPriceSource(),
            reference_date=date(2026, 12, 12),
        )
    assert outcome.statements_ingested == 1
    assert outcome.price_bars_ingested == 0
    assert "PRICE_PROVIDER_UNAVAILABLE" in {f.code for f in outcome.data_quality.flags}
    assert "price_bars" in outcome.data_quality.missing_inputs


def test_ingest_rewrites_adapter_placeholder_ids_before_storage(
    m1_sessionmaker: sessionmaker[Session],
) -> None:
    with m1_sessionmaker() as db:
        outcome = ingest_company(
            db,
            ticker="TEST",
            edgar_client=_make_mock_edgar_client(),
            price_source=_PlaceholderPriceSource(),
            reference_date=date(2026, 12, 12),
        )
        assert outcome.price_bars_ingested == 1
        # Not yet validated by M2: the latest-price read fails closed.
        assert repository.get_latest_price_bar(db, outcome.company.company_id) is None
        _mark_bars_validated(db, outcome.instrument.instrument_id, [date(2026, 12, 11)])
        # _mark_bars_validated stamps twelve_data ids; fix the provider part.

        statuses = repository._get_tables(db)["record_validation_statuses"]
        db.execute(
            statuses.update()
            .where(statuses.c.record_id.like("%:twelve_data:unknown"))
            .values(record_id=f"{outcome.instrument.instrument_id}:2026-12-11:massive:unadjusted")
        )
        db.commit()
        latest = repository.get_latest_price_bar(db, outcome.company.company_id)
    assert latest is not None
    assert latest.bar.company_id == outcome.company.company_id
    assert latest.bar.instrument_id == outcome.instrument.instrument_id
    assert latest.bar.provider == "massive"
    assert latest.ticker == "TEST"
    assert latest.bar.close == Decimal("51.5000")
    assert latest.bar.adjustment == "unadjusted"
