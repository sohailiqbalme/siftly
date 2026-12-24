"""Integration regressions for the 2026-12-12 M1 price/macro audit findings.

Alembic-migrated SQLite + TestClient, offline fakes only.
"""

from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import sqlalchemy as sa
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.canonical import Company, Instrument, PriceBar
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m1_acquisition import repository
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.adapters.twelve_data_price_source import TwelveDataPriceSource
from app.modules.m1_acquisition.adapters.unavailable_price_source import UnavailablePriceSource
from app.modules.m1_acquisition.api import (
    get_edgar_client,
    get_market_data_source,
    reset_rate_limiters,
)
from app.modules.m1_acquisition.domain.acquisition_service import ingest_company
from app.modules.m1_acquisition.domain.price_policy import price_policy_from_config
from tests.fixtures.edgar_synthetic_fixtures import (
    SYNTHETIC_DIRECTORY_PAYLOAD,
    make_synthetic_company_facts,
    make_synthetic_submissions,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
RETRIEVED = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)
COMPANY_ID = "sec:0000000001"
INSTRUMENT_ID = "us:XNAS:TEST"


@pytest.fixture
def audit_sessionmaker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Generator[sessionmaker[Session], None, None]:
    db_url = f"sqlite:///{tmp_path / 'm1_audit.db'}"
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
    app.dependency_overrides[get_edgar_client] = lambda: _mock_edgar_client()
    app.dependency_overrides[get_market_data_source] = UnavailablePriceSource
    with TestClient(app) as client:
        yield client


def _seed_company(db: Session) -> None:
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
            company_id=COMPANY_ID,
            name="Test Synthetic Tech Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
        ),
    )
    repository.upsert_instrument(
        db,
        Instrument(
            instrument_id=INSTRUMENT_ID,
            company_id=COMPANY_ID,
            ticker="TEST",
            exchange_mic="XNAS",
            currency="USD",
        ),
    )


def _bar(
    trade_date: date,
    close: str,
    *,
    provider: str = "twelve_data",
    currency: str = "USD",
) -> PriceBar:
    return PriceBar(
        instrument_id=INSTRUMENT_ID,
        company_id=COMPANY_ID,
        trade_date=trade_date,
        currency=currency,
        open=Decimal(close),
        high=Decimal(close),
        low=Decimal(close),
        close=Decimal(close),
        volume=1000,
        provider=provider,
        adjustment="unadjusted",
        retrieved_at=RETRIEVED,
        symbol="TEST",
        exchange_mic="XNAS",
        market_code="US",
    )


def _mark_validated(db: Session, bar: PriceBar, *, is_valid: bool = True) -> None:
    tables = repository._get_tables(db)  # noqa: SLF001 - test seeding
    runs = sa.Table("validation_runs", sa.MetaData(), autoload_with=db.get_bind())
    statuses = tables["record_validation_statuses"]
    run_id = f"run-{bar.trade_date.isoformat()}-{bar.provider}-{bar.adjustment or 'unknown'}"
    if db.execute(sa.select(runs.c.id).where(runs.c.id == run_id)).first() is None:
        db.execute(
            runs.insert().values(
                id=run_id,
                company_id=COMPANY_ID,
                passed=is_valid,
                flags_count=0,
                report_json={},
                validated_at=RETRIEVED,
            )
        )
    db.execute(
        statuses.insert().values(
            id=f"status-{run_id}",
            run_id=run_id,
            company_id=COMPANY_ID,
            record_type="price_bar",
            record_id=(
                f"{INSTRUMENT_ID}:{bar.trade_date.isoformat()}:{bar.provider}"
                f":{bar.adjustment or 'unknown'}"
            ),
            is_valid=is_valid,
            flags_json=[],
            validated_at=RETRIEVED,
        )
    )


def test_latest_price_only_validated_real_completed_bars(
    audit_sessionmaker: sessionmaker[Session],
) -> None:
    with audit_sessionmaker() as db:
        _seed_company(db)
        good = _bar(date(2026, 12, 10), "50.0")
        bars = [
            good,
            _bar(date(2026, 12, 11), "51.0"),  # newer but never validated
            _bar(date(2026, 12, 11), "52.0", provider="FAKE_TEST_PROVIDER"),
            _bar(date(2027, 1, 4), "53.0"),  # future
            _bar(date(2026, 12, 11), "0", provider="massive"),  # zero close
            _bar(date(2026, 12, 11), "54.0", provider="massive", currency="EUR"),
        ]
        repository.upsert_price_bars(db, bars, INSTRUMENT_ID)
        seen: set[tuple[date, str]] = set()
        for bar in bars:
            if bar.close == Decimal("51.0"):
                continue  # the newer bar stays unvalidated on purpose
            if (bar.trade_date, bar.provider) in seen:
                continue
            seen.add((bar.trade_date, bar.provider))
            _mark_validated(db, bar)
        db.commit()
        latest = repository.get_latest_price_bar(db, COMPANY_ID, reference_date=date(2026, 12, 12))
        assert latest is not None
        assert latest.bar.trade_date == date(2026, 12, 10)
        assert latest.bar.provider == "twelve_data"
        # Scoped to a different ticker/instrument: nothing.
        assert (
            repository.get_latest_price_bar(
                db, COMPANY_ID, reference_date=date(2026, 12, 12), ticker="OTHER"
            )
            is None
        )
        scoped = repository.get_latest_price_bar(
            db,
            COMPANY_ID,
            reference_date=date(2026, 12, 12),
            ticker="TEST",
            instrument_id=INSTRUMENT_ID,
        )
        assert scoped is not None and scoped.ticker == "TEST"


def test_latest_price_provider_precedence_is_deterministic(
    audit_sessionmaker: sessionmaker[Session],
) -> None:
    with audit_sessionmaker() as db:
        _seed_company(db)
        bars = [
            _bar(date(2026, 12, 11), "51.0", provider="massive"),
            _bar(date(2026, 12, 11), "50.0", provider="twelve_data"),
        ]
        repository.upsert_price_bars(db, bars, INSTRUMENT_ID)
        for bar in bars:
            _mark_validated(db, bar)
        db.commit()
        latest = repository.get_latest_price_bar(
            db,
            COMPANY_ID,
            reference_date=date(2026, 12, 12),
            provider_precedence=("twelve_data", "massive"),
        )
        assert latest is not None
        assert latest.bar.provider == "twelve_data"
        flipped = repository.get_latest_price_bar(
            db,
            COMPANY_ID,
            reference_date=date(2026, 12, 12),
            provider_precedence=("massive", "twelve_data"),
        )
        assert flipped is not None
        assert flipped.bar.provider == "massive"


def test_provider_correction_upserts_versions_and_invalidates_validation(
    audit_sessionmaker: sessionmaker[Session],
) -> None:
    with audit_sessionmaker() as db:
        _seed_company(db)
        original = _bar(date(2026, 12, 11), "51.0")
        assert repository.upsert_price_bars(db, [original], INSTRUMENT_ID) == (1, 0)
        _mark_validated(db, original)
        db.commit()
        assert (
            repository.get_latest_price_bar(db, COMPANY_ID, reference_date=date(2026, 12, 12))
            is not None
        )
        # Identical re-fetch: unchanged, no version churn.
        assert repository.upsert_price_bars(db, [original], INSTRUMENT_ID) == (0, 1)
        # Provider correction: upserted, version bumped, validation dropped.
        corrected = _bar(date(2026, 12, 11), "49.5")
        assert repository.upsert_price_bars(db, [corrected], INSTRUMENT_ID) == (1, 0)
        db.commit()
        tables = repository._get_tables(db)  # noqa: SLF001
        price_bars = tables["price_bars"]
        row = db.execute(sa.select(price_bars)).mappings().one()
        assert Decimal(str(row["close"])) == Decimal("49.5")
        assert row["version"] == 2
        assert row["adjustment"] == "unadjusted"
        assert row["retrieved_at"] is not None
        assert (
            repository.get_latest_price_bar(db, COMPANY_ID, reference_date=date(2026, 12, 12))
            is None
        )


def _mock_edgar_client() -> SecEdgarClient:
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


class _RecordingPriceSource:
    """Returns one bar per requested end date; records fetch ranges."""

    def __init__(self, closes: dict[date, str]) -> None:
        self._closes = closes
        self.calls: list[tuple[date, date]] = []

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
        self.calls.append((start_date, end_date))
        return [
            PriceBar(
                instrument_id=f"unresolved:{symbol}",
                company_id="unresolved",
                trade_date=trade_date,
                currency=expected_currency,
                open=Decimal(close),
                high=Decimal(close),
                low=Decimal(close),
                close=Decimal(close),
                volume=1000,
                provider="twelve_data",
                adjustment="unadjusted",
                retrieved_at=RETRIEVED,
                symbol=symbol,
                exchange_mic=expected_exchange_mic,
                market_code=market_code,
            )
            for trade_date, close in sorted(self._closes.items())
            if start_date <= trade_date <= end_date + date.resolution * 30  # include intraday
        ]


def _us_policy() -> object:
    return price_policy_from_config(
        {
            "price": {
                "history_years": 5,
                "correction_overlap_days": 7,
                "markets": {
                    "US": {
                        "timezone": "America/New_York",
                        "session_close": "16:00",
                        "provider_delay_minutes": 60,
                        "trading_weekdays": [0, 1, 2, 3, 4],
                    }
                },
            }
        }
    )


def test_intraday_bar_excluded_then_final_bar_ingested_incrementally(
    audit_sessionmaker: sessionmaker[Session],
) -> None:
    # Provider returns Thu final + Fri intraday (incomplete) on Friday noon ET.
    source = _RecordingPriceSource({date(2026, 12, 10): "50.0", date(2026, 12, 11): "51.0"})
    with audit_sessionmaker() as db:
        outcome = ingest_company(
            db,
            ticker="TEST",
            edgar_client=_mock_edgar_client(),
            price_source=source,
            now=datetime(2026, 12, 11, 17, 0, tzinfo=UTC),  # Fri 12:00 ET
            price_policy=_us_policy(),  # type: ignore[arg-type]
        )
        assert outcome.price_bars_ingested == 1  # Thursday only
        assert "PRICE_INCOMPLETE_SESSION_EXCLUDED" in {
            flag.code for flag in outcome.data_quality.flags
        }
        first_start, first_end = source.calls[-1]
        assert first_end == date(2026, 12, 10)
        assert (first_end - first_start).days >= 365 * 5 - 1  # first ingest: full history

        # After Friday close + delay, the final Friday bar lands; the fetch
        # is incremental (overlap window), not another 5-year refetch.
        outcome = ingest_company(
            db,
            ticker="TEST",
            edgar_client=_mock_edgar_client(),
            price_source=source,
            now=datetime(2026, 12, 11, 22, 30, tzinfo=UTC),  # Fri 17:30 ET
            price_policy=_us_policy(),  # type: ignore[arg-type]
        )
        assert outcome.price_bars_ingested == 1  # Friday final; Thursday unchanged
        second_start, second_end = source.calls[-1]
        assert second_end == date(2026, 12, 11)
        assert second_start == date(2026, 12, 3)  # latest stored - 7d overlap


def test_adapter_to_ingest_to_metric_evidence_chain(
    audit_sessionmaker: sessionmaker[Session],
) -> None:
    """Twelve Data fixture -> ingest -> stored bar -> M3 evidence provenance."""
    payload = {
        "meta": {"symbol": "TEST", "currency": "USD", "exchange": "NASDAQ"},
        "values": [
            {
                "datetime": "2026-09-29",
                "open": "100.0",
                "high": "101.0",
                "low": "99.0",
                "close": "100.0",
                "volume": "1000",
            }
        ],
        "status": "ok",
    }
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=payload)

    source = TwelveDataPriceSource(
        "test-key",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep_fn=lambda _s: None,
        now_fn=lambda: RETRIEVED,
    )
    with audit_sessionmaker() as db:
        outcome = ingest_company(
            db,
            ticker="TEST",
            edgar_client=_mock_edgar_client(),
            price_source=source,
            now=datetime(2026, 10, 1, 22, 30, tzinfo=UTC),
            price_policy=_us_policy(),  # type: ignore[arg-type]
        )
        assert outcome.price_bars_ingested == 1
        assert seen[0].url.params["adjust"] == "none"
        tables = repository._get_tables(db)  # noqa: SLF001
        row = db.execute(sa.select(tables["price_bars"])).mappings().one()
        assert row["adjustment"] == "unadjusted"
        assert row["provider"] == "twelve_data"
        stored = PriceBar(
            instrument_id=str(row["instrument_id"]),
            company_id=str(row["company_id"]),
            trade_date=row["trade_date"],
            currency=str(row["currency"]),
            open=Decimal(str(row["open"])),
            high=Decimal(str(row["high"])),
            low=Decimal(str(row["low"])),
            close=Decimal(str(row["close"])),
            volume=int(row["volume"]),
            provider=str(row["provider"]),
            adjustment=row["adjustment"],
            retrieved_at=RETRIEVED,
            symbol="TEST",
            exchange_mic="XNAS",
            market_code="US",
        )
    from app.modules.m3_analysis.domain.inputs import resolve_latest_close

    priced = resolve_latest_close((stored,), date(2026, 9, 30), statement_currency="USD")
    assert priced is not None
    assert priced == Decimal("100.0")
    assert priced.provenance.provider == "twelve_data"
    assert priced.provenance.adjustment == "unadjusted"


def test_macro_unsupported_market_and_rate_limits(
    audit_sessionmaker: sessionmaker[Session],
) -> None:
    reset_rate_limiters()
    try:
        for client in _make_client(audit_sessionmaker):
            response = client.get("/api/v1/acquisition/macro", params={"market": "PK"})
            assert response.status_code == 200
            body = response.json()
            assert body["market_code"] == "PK"
            assert body["indicators"] == []
            assert {entry["reason_code"] for entry in body["unavailable"]} == {"unsupported_market"}
            # Ingest rate limit: 10/min per IP from config; the 11th is 429
            # with the standard bilingual error shape. Invalid payloads are
            # rejected by validation before the limiter, so send valid ones
            # that fail later (unknown ticker directory lookup is offline
            # here and may error) — the limiter runs first either way.
            statuses = [
                client.post("/api/v1/acquisition/ingest", json={"ticker": "TEST"}).status_code
                for _ in range(12)
            ]
            assert 429 in statuses
            limited = client.post("/api/v1/acquisition/ingest", json={"ticker": "TEST"})
            assert limited.status_code == 429
            error = limited.json()
            assert error["error"] == "rate_limited"
            assert error["message"] and error["message_ur"]
            assert error["request_id"] == limited.headers["X-Request-Id"]
    finally:
        reset_rate_limiters()
