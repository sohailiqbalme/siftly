# m6_evidence — integration tests: build, persist, read back, evidence view (FR-9, FR-10, FR-22).

from collections.abc import Iterator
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
from app.modules.m6_evidence import repository
from app.modules.m6_evidence.models import ReportImmutabilityError, ReportRow
from app.modules.m2_validation.models import CompanyRow, MarketRow
from tests.unit.m6_evidence.example_inputs import (
    COMPANY_ID,
    make_report,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture
def m6_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide an Alembic-migrated SQLite DB and TestClient for M6 flow tests."""
    db_file = tmp_path / "m6_evidence_integration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)

    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    command.upgrade(alembic_cfg, "head")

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


def _seed_company(db: Session, company_id: str) -> None:
    """Seed one TEST company row (market first, for the FK)."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(
        CompanyRow(
            id=company_id,
            name="Test Synthetic Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"ticker": "TEST"},
        )
    )
    db.commit()


def test_save_and_read_back_roundtrip_is_decimal_exact(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A saved report reads back equal to the built report, Decimal-exact."""
    _client, testing_session = m6_env
    with testing_session() as db:
        _seed_company(db, COMPANY_ID)
        report = make_report()
        snapshot_id = repository.save_report(db, report)
        assert snapshot_id == report.report_id

    with testing_session() as db:
        rebuilt = repository.list_latest_report(db, COMPANY_ID)
        assert rebuilt == report
        assert rebuilt is not None
        assert rebuilt.metrics.results[1].value is not None
        assert str(rebuilt.metrics.results[1].value) == "0.120000"
        assert rebuilt.metrics.results[1].previous_value is not None
        assert str(rebuilt.metrics.results[1].previous_value) == "0.100000"
        assert rebuilt.peers.comparison is not None
        assert rebuilt.peers.comparison.comparisons[0].peer_median is not None
        assert str(rebuilt.peers.comparison.comparisons[0].peer_median) == "0.100000"


def test_list_latest_returns_none_with_no_report(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """No persisted report means no latest report, not an error at this layer."""
    _client, testing_session = m6_env
    with testing_session() as db:
        _seed_company(db, COMPANY_ID)
        assert repository.list_latest_report(db, COMPANY_ID) is None


def test_get_report_by_id(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A report is retrievable by its id, and only for its own company."""
    _client, testing_session = m6_env
    with testing_session() as db:
        _seed_company(db, COMPANY_ID)
        report = make_report()
        repository.save_report(db, report)

    with testing_session() as db:
        assert repository.get_report(db, COMPANY_ID, report.report_id) == report
        assert repository.get_report(db, COMPANY_ID, "no-such-report") is None
        assert repository.get_report(db, "other-company", report.report_id) is None


def test_second_save_writes_a_new_snapshot_id(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A second run writes new rows; the latest read-back is the second run."""
    _client, testing_session = m6_env
    with testing_session() as db:
        _seed_company(db, COMPANY_ID)
        first = make_report(report_id="report-first")
        second = make_report(report_id="report-second")
        repository.save_report(db, first)
        repository.save_report(db, second)

    with testing_session() as db:
        latest = repository.list_latest_report(db, COMPANY_ID)
        assert latest is not None
        assert latest.report_id == "report-second"
        assert repository.get_report(db, COMPANY_ID, "report-first") == first


def test_saved_report_row_cannot_be_edited(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """An in-place UPDATE of a saved report row raises the immutability guard."""
    _client, testing_session = m6_env
    with testing_session() as db:
        _seed_company(db, COMPANY_ID)
        repository.save_report(db, make_report())

    with testing_session() as db:
        saved = db.get(ReportRow, make_report().report_id)
        assert saved is not None
        saved.company_id = "other-company"
        with pytest.raises(ReportImmutabilityError):
            db.flush()
        db.rollback()
