# m3_analysis — unit tests for the DB-level single-metric read (m-P12, FR-4).

from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.core.config import settings
from app.modules.m3_analysis import repository

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]
COMPANY_ID = "comp-test"


@pytest.fixture
def m3_db_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session for M3 repository unit tests."""
    db_file = tmp_path / "m3_repository.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        yield db
    engine.dispose()


def _result(metric_id: str, value: Decimal, *, period_end: date) -> MetricResult:
    """Build one synthetic TEST metric result for `period_end`."""
    return MetricResult(
        metric_id=metric_id,
        name=f"Test {metric_id}",
        company_id=COMPANY_ID,
        period_end=period_end,
        status="computed",
        value=value,
        reason="",
        version="1.0.0",
        period_type="annual",
        duration_kind="annual",
        evidence=Evidence(
            source="SEC_EDGAR",
            filing_or_field="accn-test",
            formula=f"{metric_id} test value",
            inputs={},
            timestamp=datetime(2024, 10, 15, tzinfo=UTC),
            version="1.0.0",
            result=str(value),
            output_label="system_calculated",
        ),
    )


def test_get_latest_metric_result_returns_latest_row_for_one_metric(
    m3_db_session: Session,
) -> None:
    """m-P12: the DB-level filter returns the latest row for one metric only.

    One run holds two periods of MET-001 plus MET-002; the read returns
    MET-001 at the latest period with its trend re-derived from the prior
    period in the same run — exactly what the old load-all-then-filter
    path returned — and never another metric's row.
    """
    repository.save_metric_results(
        m3_db_session,
        COMPANY_ID,
        [
            _result("MET-001", Decimal("10"), period_end=date(2023, 9, 30)),
            _result("MET-001", Decimal("12"), period_end=date(2024, 9, 30)),
            _result("MET-002", Decimal("6"), period_end=date(2024, 9, 30)),
        ],
    )

    latest = repository.get_latest_metric_result(m3_db_session, COMPANY_ID, "MET-001")

    assert latest is not None
    assert latest.metric_id == "MET-001"
    assert latest.period_end == date(2024, 9, 30)
    assert latest.value == Decimal("12")
    assert latest.previous_value == Decimal("10")
    assert latest.change == Decimal("2")
    assert latest.direction == "up"

    other = repository.get_latest_metric_result(m3_db_session, COMPANY_ID, "MET-002")
    assert other is not None
    assert other.metric_id == "MET-002"
    assert other.value == Decimal("6")
    assert other.previous_value is None


def test_get_latest_metric_result_returns_none_for_missing_metric_or_company(
    m3_db_session: Session,
) -> None:
    """m-P12: no row for the metric (or no run at all) is None, never a guess."""
    repository.save_metric_results(
        m3_db_session,
        COMPANY_ID,
        [_result("MET-001", Decimal("12"), period_end=date(2024, 9, 30))],
    )

    assert repository.get_latest_metric_result(m3_db_session, COMPANY_ID, "MET-999") is None
    assert repository.get_latest_metric_result(m3_db_session, "comp-other", "MET-001") is None


def test_get_latest_metric_result_never_answers_from_an_older_run(
    m3_db_session: Session,
) -> None:
    """m-P12: the latest snapshot is the newest run holding any metrics.

    A newer run that computed only MET-002 must not let MET-001 be
    answered from the older run — the old load-all path raised 404 there,
    and this read returns None for the same case.
    """
    repository.save_metric_results(
        m3_db_session,
        COMPANY_ID,
        [_result("MET-001", Decimal("12"), period_end=date(2024, 9, 30))],
    )
    repository.save_metric_results(
        m3_db_session,
        COMPANY_ID,
        [_result("MET-002", Decimal("6"), period_end=date(2024, 9, 30))],
    )

    assert repository.get_latest_metric_result(m3_db_session, COMPANY_ID, "MET-001") is None
    latest_other = repository.get_latest_metric_result(m3_db_session, COMPANY_ID, "MET-002")
    assert latest_other is not None
    assert latest_other.value == Decimal("6")
