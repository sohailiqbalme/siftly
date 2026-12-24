# m6_evidence — integration tests: build, persist, read back, evidence view (FR-9, FR-10, FR-22).

from collections.abc import Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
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
from app.modules.m2_validation.api import validate_company
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PriceBarRow,
)
from app.modules.m3_analysis.api import calculate_and_persist_metrics
from app.modules.m4_risk.api import evaluate_and_persist_rules
from app.modules.m5_peers.api import compare_and_persist_peers
from app.modules.m6_evidence import repository
from app.modules.m6_evidence.models import ReportImmutabilityError, ReportRow
from tests.unit.m3_analysis.example_inputs import (
    EXAMPLE_CURRENT,
    EXAMPLE_PRIOR,
)
from tests.unit.m6_evidence.example_inputs import (
    COMPANY_ID,
    make_report,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
TARGET_ID = "sec:0000000001"
PEER1_ID = "sec:0000000002"
PEER2_ID = "sec:0000000003"
PEER3_ID = "sec:0000000004"
NOSTMT_ID = "sec:0000000005"
RUNS_NONE_ID = "sec:0000000006"

# Per-company current-period net income (revenue is 1000 for all), so the
# net margins differ by hand: target 0.12, peer1 0.06, peer2 0.10, peer3 0.20.
CURRENT_NET_INCOME = {
    TARGET_ID: Decimal("120"),
    PEER1_ID: Decimal("60"),
    PEER2_ID: Decimal("100"),
    PEER3_ID: Decimal("200"),
    RUNS_NONE_ID: Decimal("120"),
}
CLOSES = {
    TARGET_ID: [Decimal("100"), Decimal("120")],
    PEER1_ID: [Decimal("50"), Decimal("60")],
    PEER2_ID: [Decimal("90"), Decimal("100")],
    PEER3_ID: [Decimal("105"), Decimal("110")],
    RUNS_NONE_ID: [Decimal("100"), Decimal("120")],
}
TICKERS = {
    TARGET_ID: "TEST",
    PEER1_ID: "TEST1",
    PEER2_ID: "TEST2",
    PEER3_ID: "TEST3",
    NOSTMT_ID: "TEST5",
    RUNS_NONE_ID: "TEST6",
}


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


def _seed_pipeline_company(db: Session, company_id: str, *, with_statements: bool = True) -> None:
    """Seed one TEST company with annual statements and price bars."""
    db.add(
        CompanyRow(
            id=company_id,
            name=f"Test Synthetic {company_id[-1]}",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"sec_cik": company_id, "ticker": TICKERS[company_id]},
        )
    )
    db.add(
        InstrumentRow(
            id=f"us:XNAS:{TICKERS[company_id]}",
            company_id=company_id,
            ticker=TICKERS[company_id],
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    if not with_statements:
        return
    periods = (
        (date(2023, 9, 30), EXAMPLE_PRIOR, "stmt-2023"),
        (date(2024, 9, 30), EXAMPLE_CURRENT, "stmt-2024"),
    )
    for period_end, items, statement_id in periods:
        statement_items = dict(items)
        if period_end == date(2024, 9, 30):
            statement_items["net_income"] = CURRENT_NET_INCOME[company_id]
        db.add(
            FinancialStatementRow(
                id=f"{statement_id}-{company_id[-1]}",
                company_id=company_id,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=f"accn-{statement_id}-{company_id[-1]}",
                filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
                items={key: str(value) for key, value in statement_items.items()},
            )
        )
    trade_dates = [date(2023, 9, 29), date(2024, 9, 27)]
    for trade_date, close in zip(trade_dates, CLOSES[company_id], strict=True):
        db.add(
            PriceBarRow(
                id=f"us:XNAS:{TICKERS[company_id]}:{trade_date.isoformat()}:SYNTHETIC",
                instrument_id=f"us:XNAS:{TICKERS[company_id]}",
                company_id=company_id,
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


def _seed_all(db: Session) -> None:
    """Seed the market, exchange, and every TEST company; validate the stated ones."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    for company_id in (TARGET_ID, PEER1_ID, PEER2_ID, PEER3_ID, RUNS_NONE_ID):
        _seed_pipeline_company(db, company_id)
    _seed_pipeline_company(db, NOSTMT_ID, with_statements=False)
    db.commit()
    for company_id in (TARGET_ID, PEER1_ID, PEER2_ID, PEER3_ID, RUNS_NONE_ID):
        report = validate_company(db, company_id)
        assert report.passed is True


def _persist_upstream_runs(db: Session, company_id: str) -> None:
    """Persist the M3, M4 and M5 runs a report assembles from."""
    calculate_and_persist_metrics(db, company_id)
    evaluate_and_persist_rules(db, company_id)
    compare_and_persist_peers(db, company_id, [PEER1_ID, PEER2_ID, PEER3_ID])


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


def test_post_builds_report_and_get_reads_it_back(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """POST builds + persists a full report; GET reads the same report back."""
    client, testing_session = m6_env
    with testing_session() as db:
        _seed_all(db)
        _persist_upstream_runs(db, TARGET_ID)

    response = client.post(f"/api/v1/evidence/companies/{TARGET_ID}")
    assert response.status_code == 201
    body = response.json()
    assert body["snapshot_id"]
    report = body["report"]
    assert report["report_id"] == body["snapshot_id"]
    assert report["company_id"] == TARGET_ID
    assert report["metrics"]["status"] == "available"
    assert report["findings"]["status"] == "available"
    assert report["peers"]["status"] == "available"
    assert report["data_quality"]["status"] == "available"
    assert report["data_quality"]["provenance_complete"] is True
    assert report["data_quality"]["provenance_gaps"] == []
    metric_ids = {row["metric_id"] for row in report["metrics"]["results"]}
    assert "MET-005" in metric_ids
    net_margin_2024 = next(
        row
        for row in report["metrics"]["results"]
        if row["metric_id"] == "MET-005" and row["period_end"] == "2024-09-30"
    )
    assert net_margin_2024["value"] == "0.12"  # Numeric(38,12), no fake trailing precision
    assert net_margin_2024["evidence"]["output_label"] == "system_calculated"
    assert net_margin_2024["previous_value"] == "0.111111111111"
    assert net_margin_2024["change"] == "0.008888888889"
    assert net_margin_2024["direction"] == "up"
    assert report["metrics"]["chart_series"]
    series = next(
        item for item in report["metrics"]["chart_series"] if item["metric_id"] == "MET-005"
    )
    assert series["periods"] == ["2023-09-30", "2024-09-30"]
    assert series["values"] == ["0.111111111111", "0.12"]
    assert series["labels"] == ["2023-09-30", "2024-09-30"]
    assert len(report["findings"]["findings"]) == 8
    assert report["peers"]["comparison"]["target_company_id"] == TARGET_ID
    assert len(report["peers"]["comparison"]["comparisons"]) == 26

    response = client.get(f"/api/v1/evidence/companies/{TARGET_ID}")
    assert response.status_code == 200
    assert response.json() == report


def test_second_post_writes_a_new_snapshot_id(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A second POST writes new rows; GET returns the second run."""
    client, testing_session = m6_env
    with testing_session() as db:
        _seed_all(db)
        _persist_upstream_runs(db, TARGET_ID)

    first = client.post(f"/api/v1/evidence/companies/{TARGET_ID}").json()
    second = client.post(f"/api/v1/evidence/companies/{TARGET_ID}").json()
    assert first["snapshot_id"] != second["snapshot_id"]
    latest = client.get(f"/api/v1/evidence/companies/{TARGET_ID}").json()
    assert latest["report_id"] == second["snapshot_id"]
    old = client.get(
        f"/api/v1/evidence/companies/{TARGET_ID}/reports/{first['snapshot_id']}"
        "/figures/metric:MET-005:2024-09-30"
    )
    assert old.status_code == 200
    assert old.json()["result"] == "0.12"


def test_interleave_with_m3_m4_m5_runs_hides_nothing(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """An M3/M4/M5 run after a report run (and vice versa) hides neither latest."""
    client, testing_session = m6_env
    with testing_session() as db:
        _seed_all(db)
        _persist_upstream_runs(db, TARGET_ID)

    first = client.post(f"/api/v1/evidence/companies/{TARGET_ID}").json()
    with testing_session() as db:
        calculate_and_persist_metrics(db, TARGET_ID)
        evaluate_and_persist_rules(db, TARGET_ID)
        compare_and_persist_peers(db, TARGET_ID, [PEER1_ID, PEER2_ID, PEER3_ID])

    latest_report = client.get(f"/api/v1/evidence/companies/{TARGET_ID}").json()
    assert latest_report["report_id"] == first["snapshot_id"]
    metrics = client.get(f"/api/v1/analysis/companies/{TARGET_ID}").json()
    assert metrics, "Expected the latest M3 run to survive the report run"
    findings = client.get(f"/api/v1/risk/companies/{TARGET_ID}").json()
    assert len(findings) == 8
    comparison = client.get(f"/api/v1/peers/companies/{TARGET_ID}").json()
    assert comparison["target_company_id"] == TARGET_ID

    second = client.post(f"/api/v1/evidence/companies/{TARGET_ID}").json()
    assert second["snapshot_id"] != first["snapshot_id"]
    metrics_after = client.get(f"/api/v1/analysis/companies/{TARGET_ID}").json()
    assert metrics_after == metrics, "A report run must not hide the latest metrics"
    assert (
        client.get(f"/api/v1/evidence/companies/{TARGET_ID}").json()["report_id"]
        == (second["snapshot_id"])
    )


def test_evidence_view_per_figure(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """The evidence view returns the full Evidence record for each figure kind."""
    client, testing_session = m6_env
    with testing_session() as db:
        _seed_all(db)
        _persist_upstream_runs(db, TARGET_ID)

    report = client.post(f"/api/v1/evidence/companies/{TARGET_ID}").json()["report"]
    report_id = report["report_id"]
    base = f"/api/v1/evidence/companies/{TARGET_ID}/reports/{report_id}/figures"

    metric = client.get(f"{base}/metric:MET-005:2024-09-30").json()
    assert metric["result"] == "0.12"
    assert metric["output_label"] == "system_calculated"
    assert metric["source"] == "SEC_EDGAR"
    assert metric["formula"]
    assert metric["inputs"]

    finding = client.get(f"{base}/finding:RULE-001").json()
    assert finding["output_label"] == "rule_produced"
    assert finding["result"]

    peer = client.get(f"{base}/peer:MET-005").json()
    assert peer["output_label"] == "system_calculated"
    assert peer["result"] == "0.1"

    unknown = client.get(f"{base}/metric:MET-999:2024-09-30")
    assert unknown.status_code == 404
    assert unknown.json()["error"] == "not_found"


def test_report_with_no_upstream_runs_has_all_sections_not_available(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Validated data with no M3/M4/M5 runs builds a report of missing sections."""
    client, testing_session = m6_env
    with testing_session() as db:
        _seed_all(db)

    response = client.post(f"/api/v1/evidence/companies/{RUNS_NONE_ID}")
    assert response.status_code == 201
    report = response.json()["report"]
    assert report["metrics"]["status"] == "not_available"
    assert report["metrics"]["reason"] == "no persisted metric run for this company yet"
    assert report["findings"]["status"] == "not_available"
    assert report["peers"]["status"] == "not_available"
    assert report["data_quality"]["status"] == "available"
    assert report["data_quality"]["provenance_complete"] is True


def test_unknown_company_is_404_and_no_statements_is_422(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Unknown company 404; a company with no validated statements 422."""
    client, testing_session = m6_env
    with testing_session() as db:
        _seed_all(db)

    response = client.post("/api/v1/evidence/companies/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
    response = client.get("/api/v1/evidence/companies/does-not-exist")
    assert response.status_code == 404
    response = client.post(f"/api/v1/evidence/companies/{NOSTMT_ID}")
    assert response.status_code == 422
    assert response.json()["error"] == "insufficient_data"
    response = client.get(f"/api/v1/evidence/companies/{NOSTMT_ID}")
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"


def test_evidence_view_unknown_report_or_company_is_404(
    m6_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """An unknown report id or company in the evidence view is a 404."""
    client, testing_session = m6_env
    with testing_session() as db:
        _seed_all(db)
        _persist_upstream_runs(db, TARGET_ID)

    report_id = client.post(f"/api/v1/evidence/companies/{TARGET_ID}").json()["snapshot_id"]
    response = client.get(
        f"/api/v1/evidence/companies/{TARGET_ID}/reports/no-such-report"
        "/figures/metric:MET-005:2024-09-30"
    )
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
    response = client.get(
        f"/api/v1/evidence/companies/does-not-exist/reports/{report_id}"
        "/figures/metric:MET-005:2024-09-30"
    )
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
