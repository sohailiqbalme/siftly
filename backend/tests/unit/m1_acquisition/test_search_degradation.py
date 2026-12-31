"""Company search degradation (FR-1, FR-24): provider failure honesty.

Regression tests for the search 503: a directory provider failure
(timeout, 5xx, malformed payload) used to discard local results and
fail the whole search, and a malformed directory payload read as a
false empty list. Search now falls back to a stale cached directory,
then to local stored companies, each marked degraded with a bilingual
notice and retry guidance; only when nothing could be searched does
it raise the standard bilingual 503. Offline only: fake directory
clients and httpx MockTransport, never the real SEC.
"""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.api import override_edgar_client
from app.modules.m1_acquisition.domain import acquisition_service
from app.modules.m1_acquisition.domain.acquisition_service import (
    search_companies,
    search_companies_detailed,
)
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError
from app.modules.m2_validation.models import CompanyRow, InstrumentRow
from tests.fixtures.edgar_synthetic_fixtures import SYNTHETIC_DIRECTORY_PAYLOAD

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]
TEST_USER_AGENT = "FYP-F-23-020 test@example.com"


class FakeDirectoryClient:
    """EdgarClient fake whose directory fetch is scripted per test."""

    def __init__(
        self,
        payload: dict[str, object] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.payload = payload
        self.error = error
        self.calls = 0

    def fetch_company_directory(self) -> dict[str, object]:
        self.calls += 1
        if self.error is not None:
            raise self.error
        assert self.payload is not None
        return self.payload

    def fetch_submissions(self, cik: str) -> dict[str, object]:
        raise AssertionError("search must not fetch submissions")

    def fetch_company_facts(self, cik: str) -> dict[str, object]:
        raise AssertionError("search must not fetch company facts")


def _provider_down() -> AcquisitionDomainError:
    """What SecEdgarClient raises after bounded retries on 5xx/timeout."""
    return AcquisitionDomainError("provider_unavailable", 503)


@pytest.fixture
def search_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session with one stored company (TEST)."""
    db_url = f"sqlite:///{tmp_path / 'search_degradation.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        db.add(
            CompanyRow(
                id="sec:0000000001",
                name="Test Synthetic Tech Corp",
                sector="Technology",
                market_code="US",
                fiscal_year_end_month=9,
                external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
            )
        )
        db.add(
            InstrumentRow(
                id="us:XNAS:TEST",
                company_id="sec:0000000001",
                ticker="TEST",
                exchange_mic="XNAS",
                currency="USD",
            )
        )
        db.commit()
        yield db
    engine.dispose()


def test_healthy_search_is_not_degraded(search_db: Session) -> None:
    """Directory + local both answer: full results, no notice."""
    client = FakeDirectoryClient(payload=SYNTHETIC_DIRECTORY_PAYLOAD)
    outcome = search_companies_detailed("TEST", db=search_db, edgar_client=client)
    assert [c.company_id for c in outcome.companies] == [
        "sec:0000000001",
        "sec:0000000002",
        "sec:0000000003",
    ]
    assert outcome.degraded is False
    assert outcome.state == "complete"
    assert outcome.notice_en is None
    assert outcome.notice_ur is None


def test_healthy_no_match_is_a_true_empty(search_db: Session) -> None:
    """Searched everywhere, no match: empty and not degraded."""
    client = FakeDirectoryClient(payload=SYNTHETIC_DIRECTORY_PAYLOAD)
    outcome = search_companies_detailed("ZZZZ", db=search_db, edgar_client=client)
    assert outcome.companies == []
    assert outcome.degraded is False
    assert outcome.state == "no_match"


@pytest.mark.parametrize(
    "error",
    [
        _provider_down(),
        httpx.ConnectTimeout("timed out", request=httpx.Request("GET", "https://example.invalid/")),
        AcquisitionDomainError("acquisition_failed", 502),
    ],
    ids=["provider_5xx", "timeout", "malformed_payload_error"],
)
def test_provider_failure_falls_back_to_local_results(search_db: Session, error: Exception) -> None:
    """Provider down: local companies still shown, degraded + bilingual retry notice."""
    client = FakeDirectoryClient(error=error)
    outcome = search_companies_detailed("TEST", db=search_db, edgar_client=client)
    assert [c.company_id for c in outcome.companies] == ["sec:0000000001"]
    assert outcome.degraded is True
    assert outcome.notice_en is not None
    assert "try again" in outcome.notice_en
    assert outcome.notice_ur is not None
    assert "دوبارہ کوشش" in outcome.notice_ur


@pytest.mark.parametrize(
    "payload",
    [{}, {"0": {"cik_str": "ABC", "ticker": "", "title": ""}}],
    ids=["empty_payload", "all_entries_malformed"],
)
def test_malformed_directory_is_not_a_false_empty(
    search_db: Session, payload: dict[str, object]
) -> None:
    """A directory payload with zero usable entries is a provider failure."""
    client = FakeDirectoryClient(payload=payload)
    outcome = search_companies_detailed("TEST", db=search_db, edgar_client=client)
    assert [c.company_id for c in outcome.companies] == ["sec:0000000001"]
    assert outcome.degraded is True


def test_provider_failure_with_no_local_match_is_degraded_no_match(
    search_db: Session,
) -> None:
    """QA-S3-06: saved companies searched, none matched, directory down.

    Distinct from a true no-match (degraded False, state no_match) and
    from provider-down 503 (nothing searchable): 200-style degraded
    empty outcome whose notice says this does not mean the company
    does not exist. No fake results are invented.
    """
    client = FakeDirectoryClient(error=_provider_down())
    outcome = search_companies_detailed("AAPL", db=search_db, edgar_client=client)
    assert outcome.companies == []
    assert outcome.degraded is True
    assert outcome.state == "degraded_no_match"
    assert outcome.notice_en is not None
    assert "does not mean the company does not exist" in outcome.notice_en
    assert "try again" in outcome.notice_en
    assert outcome.notice_ur is not None
    assert "دوبارہ کوشش" in outcome.notice_ur
    # The list-only view returns the same honest empty list.
    assert search_companies("AAPL", db=search_db, edgar_client=client) == []


def test_provider_failure_with_nothing_searchable_raises_503() -> None:
    """Local store down AND directory down: honest 503, never false empty."""

    class BrokenSession:
        def get_bind(self) -> object:
            raise RuntimeError("database unavailable")

    client = FakeDirectoryClient(error=_provider_down())
    with pytest.raises(AcquisitionDomainError) as exc_info:
        search_companies_detailed(
            "AAPL",
            db=BrokenSession(),  # type: ignore[arg-type]
            edgar_client=client,
        )
    assert exc_info.value.code == "provider_unavailable"
    assert exc_info.value.status_code == 503


def test_stale_cached_directory_is_served_when_refresh_fails(
    search_db: Session,
) -> None:
    """Expired cache + provider down: stale directory results, marked degraded."""
    client = FakeDirectoryClient(payload=SYNTHETIC_DIRECTORY_PAYLOAD)
    first = search_companies_detailed("TSTB", db=search_db, edgar_client=client)
    assert first.degraded is False
    # Expire the cached directory, then take the provider down.
    cached = acquisition_service._directory_cache[client]
    acquisition_service._directory_cache[client] = (0.0, cached[1], cached[2])
    client.error = _provider_down()
    outcome = search_companies_detailed("TSTB", db=search_db, edgar_client=client)
    assert [c.company_id for c in outcome.companies] == ["sec:0000000002"]
    assert outcome.degraded is True
    assert outcome.notice_en is not None
    assert "out of date" in outcome.notice_en
    assert outcome.notice_ur is not None


def test_local_store_failure_still_searches_directory() -> None:
    """Local store down: directory results return, degraded with notice."""

    class BrokenSession:
        def get_bind(self) -> object:
            raise RuntimeError("database unavailable")

    client = FakeDirectoryClient(payload=SYNTHETIC_DIRECTORY_PAYLOAD)
    outcome = search_companies_detailed(
        "TSTB",
        db=BrokenSession(),  # type: ignore[arg-type]
        edgar_client=client,
    )
    assert [c.company_id for c in outcome.companies] == ["sec:0000000002"]
    assert outcome.degraded is True
    assert outcome.notice_en is not None
    assert "incomplete" in outcome.notice_en
    assert outcome.notice_ur is not None


@contextmanager
def _endpoint_client(
    search_db: Session, handler: httpx.MockTransport
) -> Generator[TestClient, None, None]:
    """Real app + real SecEdgarClient over MockTransport, DB overridden."""
    edgar = SecEdgarClient(
        user_agent=TEST_USER_AGENT,
        http_client=httpx.Client(transport=handler),
        sleep_fn=lambda _s: None,
    )
    app = create_app()
    bind = search_db.get_bind()
    testing_session = sessionmaker(bind=bind, autoflush=False, autocommit=False)

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    override_edgar_client(edgar)
    try:
        with TestClient(app) as client:
            yield client
    finally:
        override_edgar_client(None)
        edgar.close()


def test_search_endpoint_degrades_to_local_on_provider_503(
    search_db: Session,
) -> None:
    """HTTP: provider 503 + local match -> 200 degraded with EN/UR notice."""
    transport = httpx.MockTransport(lambda _req: httpx.Response(503, json={"error": "busy"}))
    with _endpoint_client(search_db, transport) as client:
        response = client.get("/api/v1/acquisition/companies/search", params={"q": "TEST"})
    assert response.status_code == 200
    body = response.json()
    assert [c["company_id"] for c in body["companies"]] == ["sec:0000000001"]
    assert body["degraded"] is True
    assert "try again" in body["notice"]
    assert "دوبارہ کوشش" in body["notice_ur"]


def test_search_endpoint_degraded_no_match_when_provider_down(
    search_db: Session,
) -> None:
    """HTTP QA-S3-06: provider 503 + no local match -> 200 degraded_no_match.

    The empty list is explicitly degraded with a bilingual notice, so
    it cannot be read as a true no-match; no fake company is returned.
    """
    transport = httpx.MockTransport(lambda _req: httpx.Response(503, json={"error": "busy"}))
    with _endpoint_client(search_db, transport) as client:
        response = client.get("/api/v1/acquisition/companies/search", params={"q": "AAPL"})
    assert response.status_code == 200
    body = response.json()
    assert body["companies"] == []
    assert body["degraded"] is True
    assert body["state"] == "degraded_no_match"
    assert "does not mean the company does not exist" in body["notice"]
    assert "دوبارہ کوشش" in body["notice_ur"]
