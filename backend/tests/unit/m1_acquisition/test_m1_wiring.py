"""Review Round 2 (D1) — M1 production wiring (M28), CIK validation and
directory dedup (m-T06), malformed-payload parser skips (m-T07).

Offline only: SecEdgarClient instances use httpx MockTransport; no live SEC.
"""

from collections.abc import Generator
from datetime import date
from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.modules.m1_acquisition.adapters.fake_market_data_source import FakeMarketDataSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.api import (
    close_edgar_client,
    get_edgar_client,
    get_market_data_source,
    override_edgar_client,
)
from app.modules.m1_acquisition.domain.acquisition_service import ingest_company, search_companies
from app.modules.m1_acquisition.domain.edgar_parser import (
    parse_company_directory,
    parse_submissions_and_facts,
    search_directory_entries,
)
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError
from app.modules.m2_validation.models import CompanyRow, InstrumentRow
from tests.fixtures.edgar_synthetic_fixtures import (
    SYNTHETIC_DIRECTORY_PAYLOAD,
    make_synthetic_company_facts,
    make_synthetic_submissions,
)

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]
TEST_USER_AGENT = "FYP-F-23-020 test@example.com"


@pytest.fixture
def m1_db_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session for M1 wiring tests."""
    db_file = tmp_path / "m1_wiring.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        yield db
    engine.dispose()


def _make_mock_edgar_client() -> SecEdgarClient:
    """Offline SecEdgarClient serving the synthetic directory payload."""
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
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

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    return SecEdgarClient(
        user_agent=TEST_USER_AGENT,
        http_client=http_client,
        sleep_fn=lambda _s: None,
    )


# --- M28: production wiring ---------------------------------------------------


def _clear_proxy_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Drop proxy env vars for tests that build a default httpx.Client.

    This sandbox sets NO_PROXY with bracketed IPv6 entries (``[::1]``),
    which httpx parses as proxy URL patterns and rejects with InvalidURL
    when a bare httpx.Client() is built. That is sandbox noise, unrelated
    to the singleton/User-Agent behaviour under test here.
    """
    for name in (
        "all_proxy",
        "ALL_PROXY",
        "http_proxy",
        "HTTP_PROXY",
        "https_proxy",
        "HTTPS_PROXY",
        "no_proxy",
        "NO_PROXY",
    ):
        monkeypatch.delenv(name, raising=False)


def test_get_edgar_client_returns_the_singleton_with_configured_user_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M28: get_edgar_client() without an override returns one shared client."""
    _clear_proxy_env(monkeypatch)
    close_edgar_client()
    try:
        first = get_edgar_client()
        second = get_edgar_client()
        assert first is second
        assert first.user_agent == settings.sec_user_agent
        assert first.user_agent != ""
    finally:
        close_edgar_client()


def test_close_edgar_client_drops_the_singleton(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M28: close_edgar_client() closes the shared client; the next get is fresh."""
    _clear_proxy_env(monkeypatch)
    close_edgar_client()
    try:
        first = get_edgar_client()
        close_edgar_client()
        second = get_edgar_client()
        assert second is not first
    finally:
        close_edgar_client()


def test_override_edgar_client_is_returned_until_cleared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M28 (also m-T05): override_edgar_client replaces the singleton until cleared."""
    _clear_proxy_env(monkeypatch)
    mock_client = _make_mock_edgar_client()
    close_edgar_client()
    try:
        override_edgar_client(mock_client)
        assert get_edgar_client() is mock_client
        override_edgar_client(None)
        assert get_edgar_client() is not mock_client
        assert isinstance(get_edgar_client(), SecEdgarClient)
    finally:
        override_edgar_client(None)
        close_edgar_client()
        mock_client.close()


def test_get_market_data_source_fails_closed_without_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Free providers: no PRICE_PROVIDER/key = UnavailablePriceSource, never fake."""
    from app.modules.m1_acquisition.adapters.unavailable_price_source import (
        UnavailablePriceSource,
    )

    monkeypatch.setattr(settings, "price_provider", "none")
    monkeypatch.setattr(settings, "twelve_data_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "massive_api_key", SecretStr(""))
    first = get_market_data_source()
    second = get_market_data_source()
    assert first is second
    assert isinstance(first, UnavailablePriceSource)
    assert first.provider_name == "none-configured"
    assert first.health_check() is False


# --- m-T06: CIK validation and directory dedup --------------------------------


def test_ingest_with_malformed_cik_is_422(m1_db_session: Session) -> None:
    """m-T06: a CIK that is not 1-10 digits is rejected before any fetch."""
    for bad_cik in ("not-a-cik", "12345678901", "12A456"):
        with pytest.raises(AcquisitionDomainError) as exc_info:
            ingest_company(
                m1_db_session,
                ticker="TEST",
                cik=bad_cik,
                edgar_client=_make_mock_edgar_client(),
                price_source=FakeMarketDataSource(),
            )
        assert exc_info.value.code == "validation_error"
        assert exc_info.value.status_code == 422


def test_search_dedups_a_company_present_in_db_and_directory(
    m1_db_session: Session,
) -> None:
    """m-T06: a company stored locally AND in the EDGAR directory appears once."""
    m1_db_session.add(
        CompanyRow(
            id="sec:0000000001",
            name="Test Synthetic Tech Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
        )
    )
    m1_db_session.add(
        InstrumentRow(
            id="us:XNAS:TEST",
            company_id="sec:0000000001",
            ticker="TEST",
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    m1_db_session.commit()
    results = search_companies("TEST", db=m1_db_session, edgar_client=_make_mock_edgar_client())
    found_ids = [company.company_id for company in results]
    # The stored TEST company and its directory entry are the same company:
    # it appears exactly once, alongside the other directory matches.
    assert found_ids.count("sec:0000000001") == 1
    assert found_ids == ["sec:0000000001", "sec:0000000002", "sec:0000000003"]


# --- m-T07: malformed-payload parser skips -------------------------------------


def test_parse_company_directory_skips_malformed_entries() -> None:
    """m-T07: entries missing ticker/title or with a non-digit CIK are skipped."""
    payload: dict[str, object] = {
        "0": {"cik_str": 1, "ticker": "TEST", "title": "Test Synthetic Tech Corp"},
        "1": {"cik_str": 2, "ticker": "", "title": "No Ticker Corp"},
        "2": {"cik_str": 3, "ticker": "NT", "title": ""},
        "3": {"cik_str": "ABC", "ticker": "BAD", "title": "Bad CIK Corp"},
        "4": {"cik_str": 4, "ticker": "GOOD", "title": "Good Corp"},
    }
    entries = parse_company_directory(payload)
    assert [entry.ticker for entry in entries] == ["TEST", "GOOD"]
    assert entries[0].cik10 == "0000000001"


def test_search_directory_entries_empty_query_returns_nothing() -> None:
    """m-T07: an empty or blank search query matches nothing."""
    entries = parse_company_directory(SYNTHETIC_DIRECTORY_PAYLOAD)
    assert search_directory_entries(entries, "") == []
    assert search_directory_entries(entries, "   ") == []


def test_parse_submissions_skips_filings_with_no_period_end_or_accession() -> None:
    """m-T07: filings with no usable period end, or no accession, produce no statement."""
    submissions: dict[str, object] = {
        "name": "Test Synthetic Tech Corp",
        "sicDescription": "Technology",
        "fiscalYearEnd": "0930",
        "filings": {
            "recent": {
                "form": ["10-K", "10-Q"],
                "filingDate": ["", "2026-07-30"],
                "reportDate": ["", "2026-06-30"],
                "accessionNumber": ["0000000001-26-000010", ""],
            }
        },
    }
    _company, _instrument, statements, _flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload={"facts": {}},
    )
    assert statements == []


def test_parse_submissions_non_string_date_falls_back_to_filing_date() -> None:
    """m-T07: a non-string report date is ignored; the filing date is used."""
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
    )
    recent = submissions["filings"]["recent"]  # type: ignore[index]
    recent["reportDate"] = [20260930]
    _company, _instrument, statements, _flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload={"facts": {}},
    )
    assert len(statements) == 1
    # The non-string report date is ignored; the filing date (2026-10-30) is used.
    assert statements[0].period_end == date(2026, 10, 30)


def test_parse_submissions_non_string_report_and_filing_dates_skip_the_filing() -> None:
    """m-T07: a filing whose dates are both non-strings has no period end and is skipped."""
    submissions = make_synthetic_submissions(
        name="Test Synthetic Tech Corp",
        sic_description="Technology",
        fiscal_year_end="0930",
        recent_filings=[("10-K", "2026-10-30", "2026-09-30", "0000000001-26-000010")],
    )
    recent = submissions["filings"]["recent"]  # type: ignore[index]
    recent["reportDate"] = [None]
    recent["filingDate"] = [20261030]
    _company, _instrument, statements, _flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload={"facts": {}},
    )
    assert statements == []
