# m3_analysis — integration tests: calculate + persist + read back (FR-4, FR-22).

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.core.db import get_db
from app.main import create_app
from app.modules.m2_validation.api import (
    ImmutabilityError,
    list_valid_statements,
    validate_company,
)
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    MetricResultRow,
    PriceBarRow,
)
from app.modules.m3_analysis import repository as m3_repository
from app.modules.m3_analysis.api import calculate_metrics
from app.modules.m3_analysis.repository import list_latest_metric_results
from tests.unit.m3_analysis.example_inputs import (
    EXAMPLE_CURRENT,
    EXAMPLE_PRIOR,
    EXAMPLE_PRIOR2,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
COMPANY_ID = "sec:0000000001"


@pytest.fixture
def m3_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide an Alembic-migrated SQLite DB and TestClient for M3 flow tests."""
    db_file = tmp_path / "m3_analysis_integration.db"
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


def _seed_company(db: Session) -> None:
    """Seed one TEST company with three annual statements and three price bars."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    db.add(
        CompanyRow(
            id=COMPANY_ID,
            name="Test Synthetic Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
        )
    )
    db.add(
        InstrumentRow(
            id="us:XNAS:TEST",
            company_id=COMPANY_ID,
            ticker="TEST",
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    periods = (
        (date(2022, 9, 30), EXAMPLE_PRIOR2, "stmt-2022"),
        (date(2023, 9, 30), EXAMPLE_PRIOR, "stmt-2023"),
        (date(2024, 9, 30), EXAMPLE_CURRENT, "stmt-2024"),
    )
    for period_end, items, statement_id in periods:
        db.add(
            FinancialStatementRow(
                id=statement_id,
                company_id=COMPANY_ID,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-{statement_id}",
                filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
                items={key: str(value) for key, value in items.items()},
            )
        )
    for trade_date, close in (
        (date(2022, 9, 30), Decimal("90")),
        (date(2023, 9, 29), Decimal("100")),
        (date(2024, 9, 27), Decimal("120")),
    ):
        db.add(
            PriceBarRow(
                id=f"us:XNAS:TEST:{trade_date.isoformat()}:SYNTHETIC",
                instrument_id="us:XNAS:TEST",
                company_id=COMPANY_ID,
                trade_date=trade_date,
                currency="USD",
                open=close,
                high=close,
                low=close,
                close=close,
                volume=1000,
                provider="SYNTHETIC",
            )
        )
    db.commit()


def test_analysis_endpoints_calculate_persist_and_read_back(
    m3_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """POST calculates + persists 78 results; GET reads them back with trends."""
    client, testing_session = m3_env
    with testing_session() as db:
        _seed_company(db)
        report = validate_company(db, COMPANY_ID)
        assert report.passed is True
        assert len(list_valid_statements(db, COMPANY_ID)) == 3

    response = client.post(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert response.status_code == 201
    body = response.json()
    assert body["company_id"] == COMPANY_ID
    assert body["snapshot_id"]
    assert len(body["results"]) == 78

    latest = {r["metric_id"]: r for r in body["results"] if r["period_end"] == "2024-09-30"}
    assert latest["MET-005"]["value"] == "0.12"
    assert latest["MET-005"]["direction"] == "up"
    assert latest["MET-024"]["value"] == "8"  # RM-06 original signal 5 (leverage falls)
    assert latest["MET-014"]["evidence"]["output_label"] == "provider_retrieved"

    fetched = client.get(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert fetched.status_code == 200
    assert len(fetched.json()) == 78

    one = client.get(f"/api/v1/analysis/companies/{COMPANY_ID}/metrics/MET-005")
    assert one.status_code == 200
    assert one.json()["period_end"] == "2024-09-30"
    assert one.json()["direction"] == "up"

    missing = client.get(f"/api/v1/analysis/companies/{COMPANY_ID}/metrics/MET-999")
    assert missing.status_code == 404
    assert missing.json()["error"] == "not_found"


def test_analysis_refuses_an_invalid_statement(
    m3_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A statement that fails validation never reaches a formula (fail closed)."""
    client, testing_session = m3_env
    with testing_session() as db:
        _seed_company(db)
        db.add(
            FinancialStatementRow(
                id="stmt-2025-bad",
                company_id=COMPANY_ID,
                filing_type="10-K",
                period_end=date(2025, 9, 30),
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference="accn-stmt-2025-bad",
                filed_at=datetime(2025, 10, 15, tzinfo=UTC),
                items={"revenue": "-10", "net_income": "5"},
            )
        )
        db.commit()
        report = validate_company(db, COMPANY_ID)
        assert report.passed is False
        assert len(list_valid_statements(db, COMPANY_ID)) == 3

    response = client.post(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert response.status_code == 201
    period_ends = {r["period_end"] for r in response.json()["results"]}
    assert "2025-09-30" not in period_ends
    assert len(response.json()["results"]) == 78


def test_analysis_unknown_company_is_404(
    m3_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Unknown companies and never-calculated companies return the standard 404."""
    client, _testing_session = m3_env
    response = client.post("/api/v1/analysis/companies/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
    assert response.json()["message_ur"]


def test_persisted_metric_rows_are_immutable_and_superseded_not_edited(
    m3_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A second run writes new rows under a new snapshot; old rows cannot be edited."""
    client, testing_session = m3_env
    with testing_session() as db:
        _seed_company(db)
        validate_company(db, COMPANY_ID)

    first = client.post(f"/api/v1/analysis/companies/{COMPANY_ID}")
    second = client.post(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["snapshot_id"] != second.json()["snapshot_id"]

    with testing_session() as db:
        rows = list(db.scalars(select(MetricResultRow)).all())
        assert len(rows) == 156
        saved = db.get(MetricResultRow, rows[0].id)
        assert saved is not None
        saved.value = Decimal("9.999999")
        with pytest.raises(ImmutabilityError):
            db.flush()
        db.rollback()


def test_save_metric_results_bulk_persists_a_full_run(
    m3_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Bulk save persists all 78 results of a run; read-back matches, trends kept."""
    _client, testing_session = m3_env
    with testing_session() as db:
        _seed_company(db)
        validate_company(db, COMPANY_ID)
        results = calculate_metrics(db, COMPANY_ID)
        assert len(results) == 78
        snapshot_id = m3_repository.save_metric_results(db, COMPANY_ID, results)
        assert snapshot_id
        stored = list_latest_metric_results(db, COMPANY_ID)
    assert len(stored) == 78
    latest = {r.metric_id: r for r in stored if r.period_end == date(2024, 9, 30)}
    assert latest["MET-005"].value == Decimal("0.12")
    assert latest["MET-005"].direction == "up"
    assert latest["MET-024"].value == Decimal("8")
