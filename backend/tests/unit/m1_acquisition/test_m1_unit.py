"""Offline unit tests for M1 SEC EDGAR adapter, FakeMarketDataSource, parser, and quality."""

import gc
import weakref
from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

import httpx
import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.canonical import (
    Company,
    FinancialStatement,
    Instrument,
    MarketDataSource,
    PriceBar,
)
from app.core.config import settings
from app.modules.m1_acquisition import repository
from app.modules.m1_acquisition.adapters.fake_market_data_source import FakeMarketDataSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import (
    MAX_SEC_REQUESTS_PER_SECOND,
    SecEdgarClient,
    load_sec_rate_limit_rps,
)
from app.modules.m1_acquisition.domain.acquisition_service import (
    _directory_cache,
    _get_directory_index,
    ingest_company,
    search_companies,
)
from app.modules.m1_acquisition.domain.data_quality import evaluate_ingestion_quality
from app.modules.m1_acquisition.domain.edgar_parser import (
    DirectoryEntry,
    build_directory_search_index,
    parse_company_directory,
    parse_submissions_and_facts,
    search_directory_entries,
    search_directory_index,
)
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError
from tests.fixtures.edgar_synthetic_fixtures import (
    SYNTHETIC_DIRECTORY_PAYLOAD,
    make_synthetic_company_facts,
    make_synthetic_submissions,
)

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]
TEST_USER_AGENT = "FYP-F-23-020 test@example.com"


def _make_mock_edgar_client(
    *,
    submissions: dict[str, object] | None = None,
    facts: dict[str, object] | None = None,
) -> SecEdgarClient:
    """Offline SecEdgarClient serving synthetic directory/submissions/facts payloads."""
    default_submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[
            ("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010"),
            ("10-Q", "2026-07-30", "2026-06-30", "0000000001-26-000007"),
        ],
        tickers=["TEST"],
        exchanges=["Nasdaq"],
    )
    default_facts = make_synthetic_company_facts(
        revenue_facts=[
            ("0000000001-26-000010", "2026-09-30", "2500.50"),
            ("0000000001-26-000007", "2026-06-30", "620.25"),
        ],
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
            return httpx.Response(200, json=submissions or default_submissions)
        if "/companyfacts/" in url:
            return httpx.Response(200, json=facts or default_facts)
        return httpx.Response(404, json={"error": "not found"})

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    return SecEdgarClient(
        user_agent=TEST_USER_AGENT,
        http_client=http_client,
        sleep_fn=lambda _s: None,
    )


@pytest.fixture
def m1_db_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session for ingest_company unit tests."""
    db_file = tmp_path / "m1_unit.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        yield db
    engine.dispose()


def _test_company(*, fye_month: int = 9) -> Company:
    return Company(
        company_id="sec:0000000001",
        name="Test Synthetic Corp",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=fye_month,
        external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
    )


def _other_test_company() -> Company:
    return Company(
        company_id="sec:0000000002",
        name="Other Test Corp",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=9,
        external_ids={"sec_cik": "0000000002", "ticker": "OTHR"},
    )


def _test_statement(
    *,
    statement_id: str = "stmt-2026",
    period_end: date = date(2026, 9, 30),
    filed_at: datetime = datetime(2026, 10, 15, 12, 0, 0, tzinfo=UTC),
) -> FinancialStatement:
    return FinancialStatement(
        statement_id=statement_id,
        company_id="sec:0000000001",
        filing_type="10-K",
        period_end=period_end,
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=f"accn-{statement_id}",
        filed_at=filed_at,
        items={"revenue": Decimal("1000.0000"), "net_income": Decimal("120.0000")},
    )


def _statement_for(
    *,
    statement_id: str,
    company_id: str = "sec:0000000001",
    filing_type: Literal["10-K", "10-Q", "8-K", "annual", "quarterly"] = "10-K",
    period_end: date = date(2026, 9, 30),
    items: dict[str, Decimal] | None = None,
    filed_at: datetime = datetime(2026, 10, 15, 12, 0, 0, tzinfo=UTC),
) -> FinancialStatement:
    """A statement with configurable company, form and items (repository tests)."""
    return FinancialStatement(
        statement_id=statement_id,
        company_id=company_id,
        filing_type=filing_type,
        period_end=period_end,
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=f"accn-{statement_id}",
        filed_at=filed_at,
        items=dict(items) if items is not None else {},
    )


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
    assert "never wired" in adapter.licence_tier_note
    assert adapter.fetch_daily_prices(
        "TEST", "US", date(2026, 12, 1), date(2026, 12, 5), expected_currency="USD"
    ) == [bar]
    assert (
        adapter.fetch_daily_prices(
            "TEST", "US", date(2026, 12, 2), date(2026, 12, 5), expected_currency="USD"
        )
        == []
    )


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


def test_sec_client_transport_error_retries_three_times_then_provider_unavailable() -> None:
    """T8: get_with_retry on ConnectError retries 3x, then SecEdgarClient raises 503."""
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("connection refused", request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            http_client=http_client,
            sleep_fn=lambda _s: None,
        )
        with pytest.raises(AcquisitionDomainError) as exc_info:
            client.fetch_company_directory()

    assert exc_info.value.code == "provider_unavailable"
    assert exc_info.value.status_code == 503
    assert attempts == 3


def test_sec_client_maps_404_and_malformed_payloads() -> None:
    """T9: SEC 404 -> not_found; invalid-JSON 200 and JSON-list 200 -> acquisition_failed 502."""
    with httpx.Client(
        transport=httpx.MockTransport(lambda _req: httpx.Response(404, json={"error": "not found"}))
    ) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            http_client=http_client,
            sleep_fn=lambda _s: None,
        )
        with pytest.raises(AcquisitionDomainError) as exc_info:
            client.fetch_submissions("0000000001")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404

    with httpx.Client(
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, content=b"not json"))
    ) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            http_client=http_client,
            sleep_fn=lambda _s: None,
        )
        with pytest.raises(AcquisitionDomainError) as exc_info:
            client.fetch_submissions("0000000001")
    assert exc_info.value.code == "acquisition_failed"
    assert exc_info.value.status_code == 502

    with httpx.Client(
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, json=[{"a": 1}]))
    ) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            http_client=http_client,
            sleep_fn=lambda _s: None,
        )
        with pytest.raises(AcquisitionDomainError) as exc_info:
            client.fetch_company_facts("0000000001")
    assert exc_info.value.code == "acquisition_failed"
    assert exc_info.value.status_code == 502


def test_sec_client_rejects_empty_user_agent() -> None:
    """T10: SecEdgarClient with an empty or blank User-Agent raises ValueError."""
    with pytest.raises(ValueError, match="User-Agent"):
        SecEdgarClient(user_agent="")
    with pytest.raises(ValueError, match="User-Agent"):
        SecEdgarClient(user_agent="   ")


def test_edgar_parser_non_decimal_fact_flagged_and_excluded() -> None:
    """T11: non-decimal XBRL fact val 'N/A' -> INVALID_NUMERIC_VALUE, fact excluded."""
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
    )
    facts = make_synthetic_company_facts(
        revenue_facts=[("0000000001-26-000010", "2026-09-30", "N/A")],
        net_income_facts=[("0000000001-26-000010", "2026-09-30", "400.10")],
        assets_facts=[],
        equity_facts=[],
        ocf_facts=[],
    )
    _company, _inst, statements, flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload=facts,
    )
    assert len(statements) == 1
    assert "revenue" not in statements[0].items
    assert statements[0].items["net_income"] == Decimal("400.10")
    assert "INVALID_NUMERIC_VALUE" in {f.code for f in flags}


def test_edgar_parser_invalid_or_missing_fiscal_year_end_defaults_to_december() -> None:
    """T12: fiscalYearEnd '9999' (and absent) -> month 12 + MISSING_FISCAL_YEAR_END flag."""
    base = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="9999",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
    )
    facts = make_synthetic_company_facts(
        revenue_facts=[],
        net_income_facts=[],
        assets_facts=[],
        equity_facts=[],
        ocf_facts=[],
    )
    company, _inst, _stmts, flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=base,
        facts_payload=facts,
    )
    assert company.fiscal_year_end_month == 12
    assert "MISSING_FISCAL_YEAR_END" in {f.code for f in flags}

    no_fye = dict(base)
    del no_fye["fiscalYearEnd"]
    company2, _inst2, _stmts2, flags2 = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=no_fye,
        facts_payload=facts,
    )
    assert company2.fiscal_year_end_month == 12
    assert "MISSING_FISCAL_YEAR_END" in {f.code for f in flags2}


def test_edgar_parser_facts_attach_only_for_matching_period() -> None:
    """T13: XBRL facts attach ONLY when the facts bucket period matches the statement.

    Facts under the same accession but a different period_end must NOT be attached;
    the statement keeps empty items and is flagged missing by the quality check.
    """
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
    )
    facts = make_synthetic_company_facts(
        revenue_facts=[("0000000001-26-000010", "2025-09-30", "2500.50")],
        net_income_facts=[("0000000001-26-000010", "2025-09-30", "400.10")],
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
    assert len(statements) == 1
    assert statements[0].period_end == date(2026, 9, 30)
    assert statements[0].items == {}

    report = evaluate_ingestion_quality(
        company=company,
        statements=statements,
        price_bars=[],
        parser_flags=parser_flags,
        reference_date=date(2026, 12, 6),
    )
    assert "MISSING_STATEMENT_INPUT" in {f.code for f in report.flags}
    assert "revenue" in report.missing_inputs


def test_quality_empty_statements_is_missing_statements_error() -> None:
    """T14: evaluate_ingestion_quality with statements=[] -> MISSING_STATEMENTS, passed=False."""
    report = evaluate_ingestion_quality(
        company=_test_company(),
        statements=[],
        price_bars=[],
        reference_date=date(2026, 12, 6),
    )
    assert report.passed is False
    missing = [f for f in report.flags if f.code == "MISSING_STATEMENTS"]
    assert len(missing) == 1
    assert missing[0].severity == "error"
    assert "financial_statements" in report.missing_inputs


def test_quality_future_period_date_flagged() -> None:
    """T15: statement period_end after the reference date -> FUTURE_PERIOD_DATE."""
    future_stmt = _test_statement(
        statement_id="stmt-future",
        period_end=date(2027, 1, 15),
        filed_at=datetime(2027, 2, 1, 12, 0, 0, tzinfo=UTC),
    )
    report = evaluate_ingestion_quality(
        company=_test_company(fye_month=1),
        statements=[future_stmt],
        price_bars=[],
        reference_date=date(2026, 12, 6),
    )
    assert report.passed is False
    assert "FUTURE_PERIOD_DATE" in {f.code for f in report.flags}


def test_ingest_with_unhealthy_price_source_flags_unavailable_and_zero_bars(
    m1_db_session: Session,
) -> None:
    """T16: ingest with FakeMarketDataSource(healthy=False) -> PRICE_PROVIDER_UNAVAILABLE."""
    outcome = ingest_company(
        m1_db_session,
        ticker="TEST",
        edgar_client=_make_mock_edgar_client(),
        price_source=FakeMarketDataSource(healthy=False),
        reference_date=date(2026, 12, 6),
    )
    assert outcome.price_bars_ingested == 0
    assert outcome.statements_ingested == 2
    assert "PRICE_PROVIDER_UNAVAILABLE" in {f.code for f in outcome.data_quality.flags}
    assert "price_bars" in outcome.data_quality.missing_inputs


def test_search_empty_query_and_ingest_unknown_ticker(m1_db_session: Session) -> None:
    """T17: search_companies('') -> []; ingest of an unknown ticker -> not_found 404."""
    assert search_companies("") == []
    assert search_companies("   ") == []

    with pytest.raises(AcquisitionDomainError) as exc_info:
        ingest_company(
            m1_db_session,
            ticker="NOPE",
            edgar_client=_make_mock_edgar_client(),
            price_source=FakeMarketDataSource(),
            reference_date=date(2026, 12, 6),
        )
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_search_stored_companies_returns_company_once_with_many_matching_instruments(
    m1_db_session: Session,
) -> None:
    """BUG-001: a company with several instruments matching one query returns once.

    The old join + DISTINCT returned one row per matching instrument and
    crashed on PostgreSQL (DISTINCT over the JSON external_ids column has
    no equality operator). SQLite tolerates DISTINCT over JSON, so this
    test pins the dedup behaviour, not the crash; the Postgres crash is
    removed by the EXISTS subquery, which no Postgres test can run on
    this VM.
    """
    repository.ensure_market_and_exchange(
        m1_db_session,
        market_code="US",
        market_name="United States",
        currency="USD",
        exchange_mic="XNAS",
        exchange_name="Nasdaq",
    )
    repository.upsert_company(m1_db_session, _test_company())
    for ticker in ("TEST", "TESTA"):
        repository.upsert_instrument(
            m1_db_session,
            Instrument(
                instrument_id=f"us:XNAS:{ticker}",
                company_id="sec:0000000001",
                ticker=ticker,
                exchange_mic="XNAS",
                currency="USD",
            ),
        )
    m1_db_session.commit()
    # Both the name ("Test Synthetic Corp") and both tickers match "TEST".
    results = repository.search_stored_companies(m1_db_session, "TEST")
    assert [company.company_id for company in results] == ["sec:0000000001"]
    assert results[0].name == "Test Synthetic Corp"
    # Ticker-only match ("TESTA" is not in the company name) also returns once.
    ticker_only = repository.search_stored_companies(m1_db_session, "TESTA")
    assert [company.company_id for company in ticker_only] == ["sec:0000000001"]


def test_prune_empty_8k_statements_removes_only_empty_8k_rows(
    m1_db_session: Session,
) -> None:
    """M-P3-19: prune deletes only empty 8-K rows for the company; 0 when none empty."""
    repository.upsert_company(m1_db_session, _test_company())
    repository.upsert_company(m1_db_session, _other_test_company())
    repository.insert_statements_if_absent(
        m1_db_session,
        [
            _statement_for(statement_id="stmt-8k-empty", filing_type="8-K", items={}),
            _statement_for(
                statement_id="stmt-8k-full",
                filing_type="8-K",
                period_end=date(2026, 6, 30),
                items={"revenue": Decimal("10")},
            ),
            _statement_for(statement_id="stmt-10k-empty", items={}),
            _statement_for(
                statement_id="stmt-8k-other",
                company_id="sec:0000000002",
                filing_type="8-K",
                items={},
            ),
        ],
    )
    m1_db_session.commit()

    assert repository.prune_empty_8k_statements(m1_db_session, "sec:0000000001") == 1
    m1_db_session.commit()
    remaining = repository.list_statements_for_company(m1_db_session, "sec:0000000001")
    assert {stmt.statement_id for stmt in remaining} == {"stmt-8k-full", "stmt-10k-empty"}
    # Nothing left to prune: a second run is a no-op returning 0.
    assert repository.prune_empty_8k_statements(m1_db_session, "sec:0000000001") == 0
    # The other company's empty 8-K is untouched.
    other = repository.list_statements_for_company(m1_db_session, "sec:0000000002")
    assert [stmt.statement_id for stmt in other] == ["stmt-8k-other"]


def test_insert_statements_refreshes_changed_items_and_skips_identical_duplicates(
    m1_db_session: Session,
) -> None:
    """AUD-024: a changed re-ingest inserts a new version; identical rows are skipped."""
    repository.upsert_company(m1_db_session, _test_company())
    original = _statement_for(statement_id="stmt-2026", items={"revenue": Decimal("1000")})
    assert repository.insert_statements_if_absent(m1_db_session, [original]) == (1, 0)
    m1_db_session.commit()

    changed = _statement_for(
        statement_id="stmt-2026-v2",
        items={"revenue": Decimal("2000")},
        filed_at=datetime(2026, 10, 20, 12, 0, 0, tzinfo=UTC),
    )
    assert repository.insert_statements_if_absent(m1_db_session, [changed]) == (1, 0)
    m1_db_session.commit()
    stored = repository.list_statements_for_company(m1_db_session, "sec:0000000001")
    # History is retained: original v1 plus restated v2 superseding it.
    assert len(stored) == 2
    by_version = {stmt.version: stmt for stmt in stored}
    assert by_version[1].statement_id == "stmt-2026"
    assert by_version[1].items == {"revenue": Decimal("1000")}
    assert by_version[2].items == {"revenue": Decimal("2000")}
    assert by_version[2].supersedes_statement_id == "stmt-2026"
    assert by_version[2].filed_at == datetime(2026, 10, 20, 12, 0, 0, tzinfo=UTC)
    latest = repository.list_statements_for_company(
        m1_db_session, "sec:0000000001", latest_only=True
    )
    assert [stmt.version for stmt in latest] == [2]

    identical = _statement_for(statement_id="stmt-2026-v3", items={"revenue": Decimal("2000")})
    assert repository.insert_statements_if_absent(m1_db_session, [identical]) == (0, 1)
    m1_db_session.commit()
    assert len(repository.list_statements_for_company(m1_db_session, "sec:0000000001")) == 2


def test_insert_statements_bulk_refresh_leaves_other_companies_untouched(
    m1_db_session: Session,
) -> None:
    """AUD-024: bulk re-ingest versions several lineages; other companies untouched."""
    repository.upsert_company(m1_db_session, _test_company())
    repository.upsert_company(m1_db_session, _other_test_company())
    repository.insert_statements_if_absent(
        m1_db_session,
        [
            _statement_for(statement_id="stmt-a", items={"revenue": Decimal("1000")}),
            _statement_for(
                statement_id="stmt-b",
                period_end=date(2026, 6, 30),
                items={"revenue": Decimal("500")},
            ),
            _statement_for(
                statement_id="stmt-other",
                company_id="sec:0000000002",
                items={"revenue": Decimal("700")},
            ),
        ],
    )
    m1_db_session.commit()

    refreshed = repository.insert_statements_if_absent(
        m1_db_session,
        [
            _statement_for(statement_id="stmt-a-v2", items={"revenue": Decimal("1100")}),
            _statement_for(
                statement_id="stmt-b-v2",
                period_end=date(2026, 6, 30),
                items={"revenue": Decimal("550")},
            ),
        ],
    )
    assert refreshed == (2, 0)
    m1_db_session.commit()

    stored = repository.list_statements_for_company(
        m1_db_session, "sec:0000000001", latest_only=True
    )
    latest_items = {stmt.period_end: stmt.items for stmt in stored}
    assert latest_items[date(2026, 9, 30)] == {"revenue": Decimal("1100")}
    assert latest_items[date(2026, 6, 30)] == {"revenue": Decimal("550")}
    # Both originals are retained as v1 rows.
    all_rows = repository.list_statements_for_company(m1_db_session, "sec:0000000001")
    assert len(all_rows) == 4
    other = repository.list_statements_for_company(m1_db_session, "sec:0000000002")
    assert [stmt.items for stmt in other] == [{"revenue": Decimal("700")}]


def test_edgar_parser_skips_unsupported_s1_filing() -> None:
    """T34: an S-1 filing is skipped (not a supported 10-K/10-Q/8-K form)."""
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[("S-1", "2026-10-30", "2026-09-30", "0000000001-26-000099")],
    )
    facts = make_synthetic_company_facts(
        revenue_facts=[],
        net_income_facts=[],
        assets_facts=[],
        equity_facts=[],
        ocf_facts=[],
    )
    _company, _inst, statements, _flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload=facts,
    )
    assert statements == []


def test_edgar_parser_unparseable_dates_skip_and_flag_never_fabricate() -> None:
    """AUD-027: bad filingDate/reportDate skip the filing with a flag.

    No 1970-01-01 sentinel and no filingDate-as-period-end fallback:
    missing dates are explicit, never invented.
    """
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[
            ("10-K", "not-a-date", "2026-09-30", "0000000001-26-000010"),
            ("10-Q", "2026-07-30", "bad-report-date", "0000000001-26-000007"),
            ("10-Q", "2026-04-30", "2026-03-31", "0000000001-26-000003"),
        ],
    )
    facts = make_synthetic_company_facts(
        revenue_facts=[],
        net_income_facts=[],
        assets_facts=[],
        equity_facts=[],
        ocf_facts=[],
    )
    _company, _inst, statements, flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload=facts,
    )
    assert [stmt.filing_reference for stmt in statements] == ["0000000001-26-000003"]
    codes = {flag.code for flag in flags}
    assert "MISSING_FILING_DATE" in codes
    assert "MISSING_PERIOD_END" in codes
    assert all(stmt.filed_at.year != 1970 for stmt in statements)


def test_sec_edgar_client_close_is_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    """T37: close() on an owned client (twice) is a no-op-safe call; non-owned client stays open."""
    # Bare httpx.Client() reads proxy env vars; this VM's NO_PROXY carries bracketed
    # IPv6 entries that httpx's URLPattern cannot parse, so clear them for this test.
    for var in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "NO_PROXY",
        "no_proxy",
    ):
        monkeypatch.delenv(var, raising=False)

    owned = SecEdgarClient(user_agent=TEST_USER_AGENT, sleep_fn=lambda _s: None)
    owned.close()
    owned.close()

    with httpx.Client(
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json=SYNTHETIC_DIRECTORY_PAYLOAD)
        )
    ) as http_client:
        shared = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            http_client=http_client,
            sleep_fn=lambda _s: None,
        )
        shared.close()
        assert http_client.is_closed is False


def test_edgar_parser_skips_empty_8k_but_keeps_8k_with_facts() -> None:
    """m-P13: an 8-K with no XBRL facts is not stored; an 8-K with facts is kept."""
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[
            ("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010"),
            ("8-K", "2026-11-15", "2026-11-15", "0000000001-26-000020"),
            ("8-K", "2026-12-01", "2026-11-30", "0000000001-26-000021"),
        ],
    )
    facts = make_synthetic_company_facts(
        revenue_facts=[
            ("0000000001-26-000010", "2026-09-30", "2500.50"),
            ("0000000001-26-000021", "2026-11-30", "10.00"),
        ],
        net_income_facts=[("0000000001-26-000010", "2026-09-30", "400.10")],
        assets_facts=[],
        equity_facts=[],
        ocf_facts=[],
    )
    _company, _inst, statements, flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload=facts,
    )
    by_accn = {stmt.filing_reference: stmt for stmt in statements}
    assert "0000000001-26-000020" not in by_accn
    assert by_accn["0000000001-26-000021"].filing_type == "8-K"
    assert by_accn["0000000001-26-000021"].items["revenue"] == Decimal("10.00")
    assert by_accn["0000000001-26-000010"].filing_type == "10-K"
    assert not any(
        flag.code == "MISSING_STATEMENT_INPUT" and "2026-11-15" in flag.reason for flag in flags
    )


def test_edgar_parser_maps_sic_description_to_canonical_sector() -> None:
    """BUG-003: the 3 seeded SIC descriptions map to Technology; raw kept in external_ids."""
    facts = make_synthetic_company_facts(
        revenue_facts=[],
        net_income_facts=[],
        assets_facts=[],
        equity_facts=[],
        ocf_facts=[],
    )
    for sic_description in (
        "Electronic Computers",
        "Semiconductors & Related Devices",
        "Services-Prepackaged Software",
    ):
        submissions = make_synthetic_submissions(
            name="Test Synthetic Tech Corp",
            sic_description=sic_description,
            fiscal_year_end="0930",
            recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
        )
        company, _inst, _statements, _flags = parse_submissions_and_facts(
            cik10="0000000001",
            ticker="TEST",
            submissions_payload=submissions,
            facts_payload=facts,
        )
        assert company.sector == "Technology"
        assert company.external_ids["sic_description"] == sic_description


def test_edgar_parser_falls_back_to_raw_sector_for_unmapped_sic_description() -> None:
    """AUD-006: Pharmaceutical Preparations maps to canonical Health Care;
    the raw SIC description stays as provenance, never as the sector."""
    facts = make_synthetic_company_facts(
        revenue_facts=[],
        net_income_facts=[],
        assets_facts=[],
        equity_facts=[],
        ocf_facts=[],
    )
    submissions = make_synthetic_submissions(
        name="Test Synthetic Pharma Corp",
        sic_description="Pharmaceutical Preparations",
        fiscal_year_end="1231",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
    )
    company, _inst, _statements, _flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload=facts,
    )
    assert company.sector == "Health Care"
    assert company.external_ids["sic_description"] == "Pharmaceutical Preparations"

    missing = make_synthetic_submissions(
        name="Test Synthetic Unknown Corp",
        sic_description="",
        fiscal_year_end="1231",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
    )
    unknown, _inst, _statements, _flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=missing,
        facts_payload=facts,
    )
    assert unknown.sector == "Unknown"  # explicit unknown (AUD-006)
    assert unknown.external_ids["sic_description"] == "Unclassified"


def _oracle_search(entries: list[DirectoryEntry], query: str, limit: int = 20) -> list[str]:
    """The pre-index search semantics, used as an oracle for the index."""
    q = query.strip().lower()
    if not q:
        return []
    matched = [entry for entry in entries if q in entry.ticker.lower() or q in entry.name.lower()]
    matched.sort(key=lambda e: (0 if e.ticker.lower() == q else 1, e.ticker))
    return [entry.ticker for entry in matched[:limit]]


def test_directory_search_index_matches_linear_search() -> None:
    """m-P14: the cached index returns exactly the old scan+sort results."""
    entries = parse_company_directory(SYNTHETIC_DIRECTORY_PAYLOAD)
    entries.extend(
        [
            DirectoryEntry(cik10="0000000004", ticker="AAP", name="Aap Industries"),
            DirectoryEntry(cik10="0000000005", ticker="APPL", name="Applied Materials"),
            DirectoryEntry(cik10="0000000006", ticker="XYZ", name="Apple Orchard Ltd"),
            DirectoryEntry(cik10="0000000007", ticker="BANK", name="Bank of Test"),
            DirectoryEntry(cik10="0000000008", ticker="TBK", name="Test Bank Corp"),
        ]
    )
    index = build_directory_search_index(entries)
    queries = [
        "tstb",
        "TEST",
        "test",
        "apl",
        "AAP",
        "appl",
        "bank",
        "synthetic",
        "tech corp",
        "test synthetic",
        "corp",
        "zzz",
        "",
        "   ",
        "t",
    ]
    for query in queries:
        indexed = [comp.external_ids["ticker"] for comp in search_directory_index(index, query)]
        assert indexed == _oracle_search(entries, query), f"query {query!r} differs"
        direct = [comp.external_ids["ticker"] for comp in search_directory_entries(entries, query)]
        assert direct == _oracle_search(entries, query), f"query {query!r} differs"


def test_directory_search_index_exact_ticker_first_and_limit() -> None:
    """m-P14: an exact ticker match sorts first and the limit caps results."""
    entries = [
        DirectoryEntry(cik10="0000000001", ticker="ZZTEST", name="Zz Test Co"),
        DirectoryEntry(cik10="0000000002", ticker="TEST", name="Test Co"),
        DirectoryEntry(cik10="0000000003", ticker="ATEST", name="A Test Co"),
    ]
    index = build_directory_search_index(entries)
    found = search_directory_index(index, "test")
    assert [comp.external_ids["ticker"] for comp in found] == ["TEST", "ATEST", "ZZTEST"]
    assert [
        comp.external_ids["ticker"] for comp in search_directory_index(index, "test", limit=2)
    ] == [
        "TEST",
        "ATEST",
    ]


def test_sec_pacing_rechecks_after_waking() -> None:
    """m-P16: a request made by another thread during the sleep is honoured on re-check.

    Pacing lives in the shared ProviderHttpClient transport (AUD-026);
    this exercises it through the public fetch path.
    """
    now = 0.0
    sleeps: list[float] = []

    def fake_clock() -> float:
        return now

    def fake_sleep(seconds: float) -> None:
        nonlocal now
        sleeps.append(seconds)
        if len(sleeps) > 3:
            raise AssertionError("pacing loop did not settle")
        now += seconds
        if len(sleeps) == 1:
            # Another thread requested while this one slept.
            client._http._last_request_at = now

    with httpx.Client(
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(200, json=SYNTHETIC_DIRECTORY_PAYLOAD)
        )
    ) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            requests_per_second=10,
            http_client=http_client,
            sleep_fn=fake_sleep,
            clock_fn=fake_clock,
        )
        client._http._last_request_at = 0.0
        client.fetch_company_directory()
    assert sleeps == [pytest.approx(0.1), pytest.approx(0.1)]
    assert client._http._last_request_at == pytest.approx(0.2)


def test_sec_pacing_exits_when_clock_does_not_advance() -> None:
    """NFR-8 regression (Round 1 m-P16): a frozen clock must not loop forever.

    The fake clock is fixed at 1000.0 and the fake sleep only records,
    never advancing time. The second fetch must sleep exactly once
    (0.1s) and return; before the fix the pacing loop appended to
    `sleeps` unboundedly and OOMed the whole test run.
    """
    sleeps: list[float] = []
    clock = [1000.0]

    def _fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    def _fake_clock() -> float:
        return clock[0]

    with httpx.Client(
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(200, json=SYNTHETIC_DIRECTORY_PAYLOAD)
        )
    ) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            http_client=http_client,
            sleep_fn=_fake_sleep,
            clock_fn=_fake_clock,
        )
        client.fetch_company_directory()
        client.fetch_company_directory()
    assert len(sleeps) == 1
    assert sleeps[0] == pytest.approx(0.1)


def test_directory_cache_evicts_dead_clients() -> None:
    """m-P17: dropping a client evicts its cached directory entry."""
    client = _make_mock_edgar_client()
    client_ref = weakref.ref(client)
    _get_directory_index(client)
    assert client in _directory_cache
    del client
    gc.collect()
    # Check this client, not the total count: entries for other dead
    # clients can be evicted by the same gc.collect() (CI flake, edad5ae).
    assert client_ref() is None


def test_edgar_parser_extracts_m3_canonical_capex_tax_debt_and_bank_tags() -> None:
    """M1 XBRL map emits M3 canonical keys and real-world tag variants."""
    submissions = make_synthetic_submissions(
        name="Synthetic Tech Giant",
        sic_description="Semiconductors & Related Devices",
        fiscal_year_end="0131",
        recent_filings=[
            ("10-K", "2026-02-25", "2026-01-25", "0000000001-26-000021"),
            ("10-Q", "2026-08-25", "2026-07-26", "0000000001-26-000050"),
        ],
    )
    facts: dict[str, object] = {
        "facts": {
            "us-gaap": {
                "RevenuesNetOfInterestExpense": {
                    "units": {
                        "USD": [
                            {
                                "accn": "0000000001-26-000021",
                                "end": "2026-01-25",
                                "val": 100000,
                            }
                        ]
                    }
                },
                "InterestExpenseNonoperating": {
                    "units": {
                        "USD": [
                            {
                                "accn": "0000000001-26-000021",
                                "end": "2026-01-25",
                                "val": 250,
                            }
                        ]
                    }
                },
                "IncomeTaxExpenseBenefit": {
                    "units": {
                        "USD": [
                            {
                                "accn": "0000000001-26-000021",
                                "end": "2026-01-25",
                                "val": 2000,
                            }
                        ]
                    }
                },
                "IncomeLossFromContinuingOperationsBeforeIncomeTaxes"
                "ExtraordinaryItemsNoncontrollingInterest": {
                    "units": {
                        "USD": [
                            {
                                "accn": "0000000001-26-000021",
                                "end": "2026-01-25",
                                "val": 12000,
                            }
                        ]
                    }
                },
                "DebtCurrent": {
                    "units": {
                        "USD": [
                            {
                                "accn": "0000000001-26-000021",
                                "end": "2026-01-25",
                                "val": 999,
                            }
                        ]
                    }
                },
                "PaymentsToAcquireProductiveAssets": {
                    "units": {
                        "USD": [
                            {
                                "accn": "0000000001-26-000021",
                                "end": "2026-01-25",
                                "val": 6042,
                            }
                        ]
                    }
                },
                "DepreciationDepletionAndAmortization": {
                    "units": {
                        "USD": [
                            {
                                "accn": "0000000001-26-000021",
                                "end": "2026-01-25",
                                "val": 2843,
                            }
                        ]
                    }
                },
            }
        }
    }
    _comp, _inst, statements, _flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="NVDA",
        submissions_payload=submissions,
        facts_payload=facts,
    )
    annual = next(stmt for stmt in statements if stmt.filing_type == "10-K")
    assert annual.items["revenue"] == Decimal("100000")
    assert annual.items["interest_expense"] == Decimal("250")
    assert annual.items["income_tax_expense"] == Decimal("2000")
    assert annual.items["pre_tax_income"] == Decimal("12000")
    assert annual.items["short_term_debt"] == Decimal("999")
    assert annual.items["capital_expenditure"] == Decimal("6042")
    assert annual.items["depreciation_and_amortisation"] == Decimal("2843")


def test_fetch_submissions_merges_archive_files_when_recent_has_few_annuals() -> None:
    """High-frequency filers (e.g. banks) pull archived 10-K filings when recent < 5."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/CIK0000000002.json"):
            return httpx.Response(
                200,
                json={
                    "name": "Bank Corp",
                    "filings": {
                        "recent": {
                            "form": ["10-K", "8-K"],
                            "filingDate": ["2026-02-20", "2026-03-01"],
                            "reportDate": ["2025-12-31", "2026-03-01"],
                            "accessionNumber": ["0002-26-0001", "0002-26-0002"],
                        },
                        "files": [{"name": "CIK0000000002-submissions-001.json"}],
                    },
                },
            )
        if url.endswith("/CIK0000000002-submissions-001.json"):
            return httpx.Response(
                200,
                json={
                    "form": ["10-K", "10-Q"],
                    "filingDate": ["2025-02-20", "2025-05-01"],
                    "reportDate": ["2024-12-31", "2025-03-31"],
                    "accessionNumber": ["0002-25-0001", "0002-25-0002"],
                },
            )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            http_client=http_client,
            sleep_fn=lambda _s: None,
        )
        payload = client.fetch_submissions("0000000002")

    recent = payload["filings"]["recent"]  # type: ignore[index]
    assert recent["form"] == ["10-K", "8-K", "10-K", "10-Q"]
    assert "0002-25-0001" in recent["accessionNumber"]


def _make_archive_guard_client(
    *,
    submissions: dict[str, object],
    archive_payloads: dict[str, dict[str, object]],
) -> tuple[SecEdgarClient, list[str]]:
    """SecEdgarClient serving `submissions` plus archive chunks, recording fetches.

    Returns the client and the list of archive file names actually fetched.
    """
    fetched: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/CIK0000000003.json"):
            return httpx.Response(200, json=submissions)
        for file_name, payload in archive_payloads.items():
            if url.endswith(f"/{file_name}"):
                fetched.append(file_name)
                return httpx.Response(200, json=payload)
        return httpx.Response(404)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = SecEdgarClient(
        user_agent=TEST_USER_AGENT,
        http_client=http_client,
        sleep_fn=lambda _s: None,
    )
    return client, fetched


def _archive_guard_submissions(
    *,
    recent_forms: list[str],
    archive_files: object,
) -> dict[str, object]:
    """Submissions payload with the given recent forms and filings.files value."""
    return {
        "name": "Archive Guard Corp",
        "filings": {
            "recent": {
                "form": recent_forms,
                "filingDate": ["2026-02-20"] * len(recent_forms),
                "reportDate": ["2025-12-31"] * len(recent_forms),
                "accessionNumber": [f"0003-26-{i:04d}" for i in range(len(recent_forms))],
            },
            "files": archive_files,
        },
    }


def test_fetch_submissions_skips_archive_when_recent_has_five_annuals() -> None:
    """m-P3-45: 5 annuals in recent -> no archive request is made."""
    client, fetched = _make_archive_guard_client(
        submissions=_archive_guard_submissions(
            recent_forms=["10-K"] * 5,
            archive_files=[{"name": "CIK0000000003-submissions-001.json"}],
        ),
        archive_payloads={
            "CIK0000000003-submissions-001.json": {"form": ["10-K"]},
        },
    )
    payload = client.fetch_submissions("0000000003")

    assert fetched == []
    recent = payload["filings"]["recent"]  # type: ignore[index]
    assert recent["form"] == ["10-K"] * 5


def test_fetch_submissions_fetches_at_most_configured_archive_cap() -> None:
    """AUD-026: 7 archive files with cap 5 -> at most 5 fetched, rest never requested."""
    archive_names = [f"CIK0000000003-submissions-{i:03d}.json" for i in range(1, 8)]
    client, fetched = _make_archive_guard_client(
        submissions=_archive_guard_submissions(
            recent_forms=["10-K"],
            archive_files=[{"name": name} for name in archive_names],
        ),
        archive_payloads={
            name: {
                "form": ["10-Q"],
                "filingDate": ["2025-05-01"],
                "reportDate": ["2025-03-31"],
                "accessionNumber": [f"0003-25-{name[26:29]}"],
            }
            for name in archive_names
        },
    )
    client.max_archive_files = 5
    payload = client.fetch_submissions("0000000003")

    assert fetched == archive_names[:5]
    assert client.submissions_truncated is True
    recent = payload["filings"]["recent"]  # type: ignore[index]
    assert recent["form"] == ["10-K"] + ["10-Q"] * 5


def test_fetch_submissions_skips_non_dict_and_empty_name_archive_entries() -> None:
    """m-P3-45: a non-dict entry and an empty-name entry are skipped, valid ones fetched."""
    client, fetched = _make_archive_guard_client(
        submissions=_archive_guard_submissions(
            recent_forms=["10-K"],
            archive_files=[
                {"name": ""},
                "not-a-dict",
                {"name": "CIK0000000003-submissions-001.json"},
                {"name": "CIK0000000003-submissions-002.json"},
            ],
        ),
        archive_payloads={
            "CIK0000000003-submissions-001.json": {
                "form": ["10-Q"],
                "filingDate": ["2025-05-01"],
                "reportDate": ["2025-03-31"],
                "accessionNumber": ["0003-25-0001"],
            },
            "CIK0000000003-submissions-002.json": {
                "form": ["10-Q"],
                "filingDate": ["2025-02-01"],
                "reportDate": ["2024-12-31"],
                "accessionNumber": ["0003-25-0002"],
            },
        },
    )
    payload = client.fetch_submissions("0000000003")

    assert fetched == [
        "CIK0000000003-submissions-001.json",
        "CIK0000000003-submissions-002.json",
    ]
    recent = payload["filings"]["recent"]  # type: ignore[index]
    assert recent["form"] == ["10-K", "10-Q", "10-Q"]


def test_fetch_submissions_handles_malformed_filings_shapes() -> None:
    """m-P3-45: non-dict filings/recent and non-list form/files return the payload as-is."""
    malformed: list[dict[str, object]] = [
        {"name": "Archive Guard Corp", "filings": "not-a-dict"},
        {
            "name": "Archive Guard Corp",
            "filings": {
                "recent": "not-a-dict",
                "files": [{"name": "CIK0000000003-submissions-001.json"}],
            },
        },
        {
            "name": "Archive Guard Corp",
            "filings": {
                "recent": {
                    "form": "10-K",
                    "filingDate": ["2026-02-20"],
                    "reportDate": ["2025-12-31"],
                    "accessionNumber": ["0003-26-0000"],
                },
                "files": [{"name": "CIK0000000003-submissions-001.json"}],
            },
        },
        {
            "name": "Archive Guard Corp",
            "filings": {
                "recent": {
                    "form": ["10-K"],
                    "filingDate": ["2026-02-20"],
                    "reportDate": ["2025-12-31"],
                    "accessionNumber": ["0003-26-0000"],
                },
                "files": "not-a-list",
            },
        },
    ]
    for submissions in malformed:
        client, fetched = _make_archive_guard_client(
            submissions=submissions,
            archive_payloads={
                "CIK0000000003-submissions-001.json": {"form": ["10-K"]},
            },
        )
        assert client.fetch_submissions("0000000003") == submissions
        assert fetched == []


# --- Exchange MIC is never assumed (no US -> XNAS default) ------------------


def _submissions_without_exchange() -> dict[str, object]:
    """Synthetic submissions with no tickers/exchanges directory arrays."""
    return make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[
            ("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010"),
            ("10-Q", "2026-07-30", "2026-06-30", "0000000001-26-000007"),
        ],
    )


def _fake_bar(exchange_mic: str) -> PriceBar:
    return PriceBar(
        instrument_id=f"us:{exchange_mic}:TEST",
        company_id="sec:0000000001",
        trade_date=date(2026, 12, 4),
        currency="USD",
        open=Decimal("50.0000"),
        high=Decimal("52.2500"),
        low=Decimal("49.7500"),
        close=Decimal("51.5000"),
        volume=2500,
        provider="FAKE_TEST_PROVIDER",
        exchange_mic=exchange_mic,
        market_code="US",
    )


def test_us_ingest_without_mic_or_directory_mic_fails_closed_for_prices(
    m1_db_session: Session,
) -> None:
    """No explicit MIC + no directory MIC: statements ingest, no bars/instrument."""
    outcome = ingest_company(
        m1_db_session,
        ticker="TEST",
        edgar_client=_make_mock_edgar_client(submissions=_submissions_without_exchange()),
        price_source=FakeMarketDataSource({"TEST": [_fake_bar("XNAS")]}),
        reference_date=date(2026, 12, 6),
    )
    assert outcome.statements_ingested == 2
    assert outcome.price_bars_ingested == 0
    assert outcome.instrument is None
    flags = {f.code: f for f in outcome.data_quality.flags}
    assert "EXCHANGE_MIC_UNRESOLVED" in flags
    # Bilingual flag: English reason plus Urdu.
    assert "قیمت" in flags["EXCHANGE_MIC_UNRESOLVED"].reason
    assert (
        repository.get_stored_instrument(m1_db_session, company_id="sec:0000000001", ticker="TEST")
        is None
    )


def test_us_ingest_with_explicit_mic_stores_bars_on_that_exchange(
    m1_db_session: Session,
) -> None:
    """An explicit NYSE MIC is used as stated — never relabelled XNAS."""
    outcome = ingest_company(
        m1_db_session,
        ticker="TEST",
        edgar_client=_make_mock_edgar_client(submissions=_submissions_without_exchange()),
        price_source=FakeMarketDataSource({"TEST": [_fake_bar("XNYS")]}),
        exchange_mic="XNYS",
        reference_date=date(2026, 12, 6),
    )
    assert outcome.price_bars_ingested == 1
    assert outcome.instrument is not None
    assert outcome.instrument.exchange_mic == "XNYS"
    assert "EXCHANGE_MIC_UNRESOLVED" not in {f.code for f in outcome.data_quality.flags}


def test_us_ingest_resolves_nyse_mic_from_submissions_directory(
    m1_db_session: Session,
) -> None:
    """Directory data saying NYSE resolves XNYS, not the old XNAS default."""
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[
            ("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010"),
            ("10-Q", "2026-07-30", "2026-06-30", "0000000001-26-000007"),
        ],
        tickers=["TEST"],
        exchanges=["NYSE"],
    )
    outcome = ingest_company(
        m1_db_session,
        ticker="TEST",
        edgar_client=_make_mock_edgar_client(submissions=submissions),
        price_source=FakeMarketDataSource({"TEST": [_fake_bar("XNYS")]}),
        reference_date=date(2026, 12, 6),
    )
    assert outcome.price_bars_ingested == 1
    assert outcome.instrument is not None
    assert outcome.instrument.exchange_mic == "XNYS"


def test_reingest_resolves_mic_from_stored_instrument(m1_db_session: Session) -> None:
    """Second ingest with no MIC anywhere reuses the stored instrument's MIC."""
    first = ingest_company(
        m1_db_session,
        ticker="TEST",
        edgar_client=_make_mock_edgar_client(submissions=_submissions_without_exchange()),
        price_source=FakeMarketDataSource({"TEST": [_fake_bar("XNYS")]}),
        exchange_mic="XNYS",
        reference_date=date(2026, 12, 6),
    )
    assert first.price_bars_ingested == 1
    second = ingest_company(
        m1_db_session,
        ticker="TEST",
        edgar_client=_make_mock_edgar_client(submissions=_submissions_without_exchange()),
        price_source=FakeMarketDataSource({"TEST": [_fake_bar("XNYS")]}),
        reference_date=date(2026, 12, 6),
    )
    assert second.instrument is not None
    assert second.instrument.exchange_mic == "XNYS"
    assert "EXCHANGE_MIC_UNRESOLVED" not in {f.code for f in second.data_quality.flags}
