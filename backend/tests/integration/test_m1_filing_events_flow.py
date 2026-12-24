"""OBS-001 filing-event flow: ingest -> store -> endpoint (synthetic, test-only).

Payloads are synthetic and unverified against a real filing. The mock
EDGAR client serves them through the real SecEdgarClient (declared
User-Agent, pacing) via MockTransport — no network.
"""

from collections.abc import Generator
from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m1_acquisition.adapters.fake_market_data_source import FakeMarketDataSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.api import get_market_data_source, override_edgar_client
from tests.fixtures.edgar_synthetic_fixtures import (
    SYNTHETIC_DIRECTORY_PAYLOAD,
    make_synthetic_company_facts,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _synthetic_submissions(rows: list[dict[str, str]], *, name: str) -> dict[str, object]:
    """Synthetic submissions payload incl. items/primaryDocument (test-only)."""
    keys = ("form", "filingDate", "reportDate", "accessionNumber", "items", "primaryDocument")
    return {
        "name": name,
        "sicDescription": "Technology",
        "fiscalYearEnd": "1231",
        "tickers": ["TEST"],
        "exchanges": ["Nasdaq"],
        "filings": {"recent": {key: [row.get(key, "") for row in rows] for key in keys}},
    }


_EVENT_ROWS = [
    {
        "form": "8-K",
        "filingDate": "2026-11-02",
        "reportDate": "2026-10-30",
        "accessionNumber": "0000000001-26-000040",
        "items": "4.02,9.01",
        "primaryDocument": "synthetic-8k.htm",
    },
    {
        "form": "NT 10-Q",
        "filingDate": "2026-08-14",
        "reportDate": "2026-06-30",
        "accessionNumber": "0000000001-26-000030",
        "primaryDocument": "synthetic-nt.htm",
    },
    {
        "form": "10-K",
        "filingDate": "2026-02-20",
        "reportDate": "2025-12-31",
        "accessionNumber": "0000000001-26-000010",
        "primaryDocument": "synthetic-10k.htm",
    },
]

_CLEAN_ROWS = [
    {
        "form": "10-K",
        "filingDate": "2026-02-20",
        "reportDate": "2025-12-31",
        "accessionNumber": "0000000002-26-000001",
        "primaryDocument": "synthetic-10k.htm",
    },
    {
        "form": "8-K",
        "filingDate": "2026-06-01",
        "reportDate": "2026-05-30",
        "accessionNumber": "0000000002-26-000002",
        "items": "2.02,9.01",
        "primaryDocument": "synthetic-8k.htm",
    },
]


@pytest.fixture
def filing_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session], str], None, None]:
    """Isolated Alembic DB + TestClient with offline synthetic EDGAR."""
    db_file = tmp_path / "filing_events.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    submissions_by_cik = {
        "0000000001": _synthetic_submissions(_EVENT_ROWS, name="Test Synthetic Tech Corp"),
        "0000000002": _synthetic_submissions(_CLEAN_ROWS, name="Test Synthetic Bank Corp"),
    }
    facts = make_synthetic_company_facts(
        revenue_facts=[("0000000001-26-000010", "2025-12-31", "2500.50")],
        net_income_facts=[("0000000001-26-000010", "2025-12-31", "400.10")],
        assets_facts=[("0000000001-26-000010", "2025-12-31", "5000.00")],
        equity_facts=[("0000000001-26-000010", "2025-12-31", "3100.00")],
        ocf_facts=[("0000000001-26-000010", "2025-12-31", "480.00")],
    )

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        assert request.headers.get("User-Agent"), "declared User-Agent required (NFR-8)"
        if url.endswith("company_tickers.json"):
            return httpx.Response(200, json=SYNTHETIC_DIRECTORY_PAYLOAD)
        for cik, payload in submissions_by_cik.items():
            if f"CIK{cik}.json" in url and "/submissions/" in url:
                return httpx.Response(200, json=payload)
        if "/companyfacts/" in url:
            return httpx.Response(200, json=facts)
        return httpx.Response(404, json={"error": "not found"})

    edgar = SecEdgarClient(
        user_agent="FYP-F-23-020 test@example.com",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep_fn=lambda _s: None,
    )
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    override_edgar_client(edgar)
    app.dependency_overrides[get_market_data_source] = lambda: FakeMarketDataSource({})

    with TestClient(app) as client:
        yield client, testing_session, db_url

    override_edgar_client(None)
    edgar.close()
    engine.dispose()


def test_ingest_stores_events_and_endpoint_serves_them(
    filing_env: tuple[TestClient, sessionmaker[Session], str],
) -> None:
    """Ingest checks the feed; the endpoint returns dated linked events."""
    client, _, _ = filing_env
    ingest = client.post("/api/v1/acquisition/ingest", json={"ticker": "TEST"})
    assert ingest.status_code == 200
    filing_events = ingest.json()["filing_events"]
    assert filing_events["status"] == "events_found"
    assert filing_events["check_id"]
    assert [e["kind"] for e in filing_events["events"]] == [
        "non_reliance_restatement",
        "late_filing_notice",
    ]

    res = client.get("/api/v1/acquisition/companies/sec:0000000001/filing-events")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "events_found"
    assert body["checked_from"] == "2026-02-20"
    assert body["checked_to"] == "2026-11-02"
    assert body["events"][0]["filing_date"] == "2026-11-02"
    assert body["events"][0]["item"] == "4.02"
    assert body["events"][0]["filing_url"] == (
        "https://www.sec.gov/Archives/edgar/data/1/000000000126000040/synthetic-8k.htm"
    )
    assert body["events"][1]["form"] == "NT 10-Q"
    # Observation only: no score/advice fields anywhere in the payload.
    assert "score" not in str(body).lower()


def test_none_found_unknown_and_never_checked(
    filing_env: tuple[TestClient, sessionmaker[Session], str],
) -> None:
    """Clean feed -> none_found + range; unknown -> 404; unchecked -> not_available."""
    client, testing_session, _ = filing_env
    ingest = client.post("/api/v1/acquisition/ingest", json={"ticker": "TSTB"})
    assert ingest.status_code == 200

    res = client.get("/api/v1/acquisition/companies/sec:0000000002/filing-events")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "none_found"
    assert body["events"] == []
    assert body["checked_from"] == "2026-02-20"
    assert body["checked_to"] == "2026-06-01"

    unknown = client.get("/api/v1/acquisition/companies/sec:9999999999/filing-events")
    assert unknown.status_code == 404

    # Simulate a company stored before OBS-001 existed: no check rows.
    with testing_session() as session:
        session.execute(text("DELETE FROM filing_events"))
        session.execute(text("DELETE FROM filing_event_checks"))
        session.commit()
    unchecked = client.get("/api/v1/acquisition/companies/sec:0000000002/filing-events")
    assert unchecked.status_code == 200
    assert unchecked.json()["status"] == "not_available"
    assert unchecked.json()["checked_from"] is None
    assert unchecked.json()["events"] == []


def test_migration_0008_downgrade_upgrade_and_pre_migration_read(
    filing_env: tuple[TestClient, sessionmaker[Session], str],
) -> None:
    """0008 downgrades cleanly; a pre-0008 DB reads not_available, not a crash."""
    client, testing_session, db_url = filing_env
    ingest = client.post("/api/v1/acquisition/ingest", json={"ticker": "TEST"})
    assert ingest.status_code == 200

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    # RM-06: 0014 downgrade refuses to discard item duration metadata.
    with pytest.raises(RuntimeError, match="item_durations"):
        command.downgrade(cfg, "0007_statement_item_sources")
    # This synthetic fixture then clears only that provenance (0014
    # durations and RM-04 statement dates) so the original 0008
    # downgrade/pre-migration-read behaviour is exercised.
    with testing_session() as session:
        session.execute(
            text(
                "UPDATE financial_statements SET period_start=NULL, "
                "acceptance_at=NULL, retrieved_at=NULL, item_durations=NULL"
            )
        )
        session.commit()
    # RM-04: 0013 downgrade still refuses while date provenance exists;
    # it is cleared above, so downgrade now proceeds past 0013/0014.
    command.downgrade(cfg, "0007_statement_item_sources")
    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    assert "filing_events" not in tables
    assert "filing_event_checks" not in tables
    engine.dispose()

    # Company still exists; without the tables the read fails closed.
    res = client.get("/api/v1/acquisition/companies/sec:0000000001/filing-events")
    assert res.status_code == 200
    assert res.json()["status"] == "not_available"

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    assert {"filing_events", "filing_event_checks"} <= tables
    engine.dispose()
    with testing_session() as session:
        count = session.execute(text("SELECT COUNT(*) FROM filing_event_checks")).scalar_one()
    assert count == 0
