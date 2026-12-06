"""Offline unit tests for M1 SEC EDGAR adapter, FakeMarketDataSource, parser, and quality."""

from datetime import date
from decimal import Decimal

import httpx
import pytest

from app.contracts.canonical import MarketDataSource, PriceBar
from app.modules.m1_acquisition.adapters.fake_market_data_source import FakeMarketDataSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import (
    MAX_SEC_REQUESTS_PER_SECOND,
    SecEdgarClient,
    load_sec_rate_limit_rps,
)
from app.modules.m1_acquisition.domain.data_quality import evaluate_ingestion_quality
from app.modules.m1_acquisition.domain.edgar_parser import (
    parse_company_directory,
    parse_submissions_and_facts,
    search_directory_entries,
)
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError
from tests.fixtures.edgar_synthetic_fixtures import (
    SYNTHETIC_DIRECTORY_PAYLOAD,
    make_synthetic_company_facts,
    make_synthetic_submissions,
)

pytestmark = pytest.mark.unit


def test_sec_client_sends_user_agent_and_enforces_rate_limit() -> None:
    """SecEdgarClient sends declared User-Agent and paces requests <= 10 req/s (NFR-8)."""
    observed_ua: list[str] = []
    sleeps: list[float] = []
    now = 100.0

    def fake_clock() -> float:
        return now

    def fake_sleep(seconds: float) -> None:
        nonlocal now
        sleeps.append(seconds)
        now += seconds

    def handler(request: httpx.Request) -> httpx.Response:
        observed_ua.append(request.headers["User-Agent"])
        return httpx.Response(200, json=SYNTHETIC_DIRECTORY_PAYLOAD)

    transport = httpx.MockTransport(handler)
    with httpx.Client(
        transport=transport,
        headers={"User-Agent": "FYP-F-23-020 test-contact@example.com"},
    ) as http_client:
        client = SecEdgarClient(
            user_agent="FYP-F-23-020 test-contact@example.com",
            requests_per_second=10,
            http_client=http_client,
            sleep_fn=fake_sleep,
            clock_fn=fake_clock,
        )
        client.fetch_company_directory()
        client.fetch_company_directory()

    assert load_sec_rate_limit_rps() <= MAX_SEC_REQUESTS_PER_SECOND
    assert observed_ua == [
        "FYP-F-23-020 test-contact@example.com",
        "FYP-F-23-020 test-contact@example.com",
    ]
    assert len(sleeps) == 1
    assert sleeps[0] == pytest.approx(0.1)


def test_sec_client_retries_and_fails_closed_on_503() -> None:
    """SecEdgarClient retries bounded times then raises AcquisitionDomainError (FR-24.3)."""
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        del request
        attempts += 1
        return httpx.Response(503, json={"error": "busy"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        client = SecEdgarClient(
            user_agent="FYP-F-23-020 test@example.com",
            http_client=http_client,
            sleep_fn=lambda _s: None,
        )
        with pytest.raises(AcquisitionDomainError) as exc_info:
            client.fetch_submissions("0000000001")

    assert exc_info.value.code == "provider_unavailable"
    assert exc_info.value.status_code == 503
    assert attempts == 3


def test_fake_market_data_source_implements_port_and_filters_dates() -> None:
    """FakeMarketDataSource implements MarketDataSource and uses Decimal bars."""
    bar = PriceBar(
        instrument_id="us:XNAS:TEST",
        company_id="sec:0000000001",
        trade_date=date(2026, 12, 1),
        currency="USD",
        open=Decimal("10.0000"),
        high=Decimal("11.0000"),
        low=Decimal("9.5000"),
        close=Decimal("10.5000"),
        volume=500,
        provider="FAKE_TEST_PROVIDER",
    )
    adapter = FakeMarketDataSource({"TEST": [bar]})
    assert isinstance(adapter, MarketDataSource)
    assert adapter.provider_name == "FAKE_TEST_PROVIDER"
    assert "Yahoo" in adapter.licence_tier_note
    assert adapter.fetch_daily_prices("TEST", "US", date(2026, 12, 1), date(2026, 12, 5)) == [bar]
    assert adapter.fetch_daily_prices("TEST", "US", date(2026, 12, 2), date(2026, 12, 5)) == []


def test_edgar_parser_and_quality_flag_missing_stale_and_fye_mismatch() -> None:
    """Parser preserves Decimal/UTC; quality flags missing inputs, stale dates, FYE mismatch."""
    entries = parse_company_directory(SYNTHETIC_DIRECTORY_PAYLOAD)
    found = search_directory_entries(entries, "tstb")
    assert len(found) == 1
    assert found[0].external_ids["sec_cik"] == "0000000002"

    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Electronic Computers",
        fiscal_year_end="0930",
        recent_filings=[
            # Mismatched fiscal month (12 vs 09) and stale (>400 days from 2026-12-06)
            ("10-K", "2025-02-01", "2024-12-31", "0000000001-25-000001"),
            ("10-Q", "2025-05-01", "2025-03-31", "0000000001-25-000002"),
        ],
    )
    facts = make_synthetic_company_facts(
        revenue_facts=[("0000000001-25-000001", "2024-12-31", "1000.25")],
        net_income_facts=[("0000000001-25-000001", "2024-12-31", "120.50")],
        assets_facts=[],
        equity_facts=[],
        ocf_facts=[],
    )
    company, _inst, statements, parser_flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload=facts,
    )
    assert company.fiscal_year_end_month == 9
    assert statements[0].items["revenue"] == Decimal("1000.25")
    assert statements[0].filed_at.tzinfo is not None

    report = evaluate_ingestion_quality(
        company=company,
        statements=statements,
        price_bars=[],
        parser_flags=parser_flags,
        reference_date=date(2026, 12, 6),
    )
    flag_codes = {flag.code for flag in report.flags}
    assert "MISSING_PRICE_DATA" in flag_codes
    assert "MISSING_STATEMENT_INPUT" in flag_codes
    assert "STALE_FILING" in flag_codes
    assert "FISCAL_YEAR_END_MISMATCH" in flag_codes
    assert "total_assets" in report.missing_inputs
    assert "operating_cash_flow" in report.missing_inputs
    assert report.stale_inputs
