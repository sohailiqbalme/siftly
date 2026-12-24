# m4_risk — integration tests: calculate metrics, run rules, persist, read back (FR-5, FR-22).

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
from app.modules.m2_validation.api import ImmutabilityError, validate_company
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PriceBarRow,
    RiskFindingRow,
)
from app.modules.m4_risk import api as risk_api
from tests.unit.m3_analysis.example_inputs import (
    EXAMPLE_CURRENT,
    EXAMPLE_PRIOR,
    EXAMPLE_PRIOR2,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
COMPANY_ID = "sec:0000000001"


@pytest.fixture
def m4_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    """Provide an Alembic-migrated SQLite DB and TestClient for M4 flow tests."""
    db_file = tmp_path / "m4_risk_integration.db"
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


def _seed_company(db: Session, *, with_statements: bool = True) -> None:
    """Seed one TEST company, with three annual statements and three price bars."""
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
    if not with_statements:
        db.commit()
        return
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


def test_risk_endpoints_evaluate_persist_and_read_back(
    m4_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """POST evaluates + persists 8 findings; GET reads them back; one rule GET works."""
    client, testing_session = m4_env
    with testing_session() as db:
        _seed_company(db)
        report = validate_company(db, COMPANY_ID)
        assert report.passed is True

    response = client.post(f"/api/v1/risk/companies/{COMPANY_ID}")
    assert response.status_code == 201
    body = response.json()
    assert body["company_id"] == COMPANY_ID
    assert body["snapshot_id"]
    assert len(body["findings"]) == 8
    by_rule = {finding["rule_id"]: finding for finding in body["findings"]}
    assert sorted(by_rule) == [f"RULE-00{index}" for index in range(1, 9)]
    # D103 project-defined thresholds are active in config: the seeded
    # company passes RULE-001 (current 2 >= 1.2, quick 1.4 >= 0.8) and
    # RULE-002; RULE-007 fires on receivables outgrowing revenue;
    # RULE-008 fires because the latest filing (2024-09-30) is stale by the
    # 400-day VAL-009 rule, even though validation passed overall.
    assert by_rule["RULE-001"]["triggered"] is False
    assert "current ratio 2 is not below 1.2" in by_rule["RULE-001"]["reason"]
    assert by_rule["RULE-002"]["triggered"] is False
    assert by_rule["RULE-007"]["triggered"] is True
    assert by_rule["RULE-007"]["label"] == "risk_finding"
    assert by_rule["RULE-006"]["triggered"] is False
    assert by_rule["RULE-008"]["triggered"] is True
    assert "stale input '10-K:2024-09-30'" in by_rule["RULE-008"]["reason"]
    for finding in body["findings"]:
        assert finding["threshold_version"] == "1.0.0-project-defined"
        assert finding["period_end"] == "2024-09-30"
        assert finding["evidence"]["output_label"] == "rule_produced"
        assert finding["evidence"]["version"] == "1.0.0-project-defined"

    # T10A: shipped D103 thresholds are set, so RULE-001–005 legs report
    # a real distance to the set limit (or not_enough_periods for
    # RULE-005 history); RULE-006–008 use no limit.
    for finding in body["findings"]:
        assert finding["threshold_distances"]
        for distance in finding["threshold_distances"]:
            assert distance["status"] in (
                "distance_available",
                "not_enough_periods",
                "figure_not_available",
                "no_limit_for_this_check",
            )
            if distance["status"] == "distance_available":
                assert distance["threshold"] is not None
                assert distance["difference"] is not None

    fetched = client.get(f"/api/v1/risk/companies/{COMPANY_ID}")
    assert fetched.status_code == 200
    assert len(fetched.json()) == 8
    # Distances persist (migration 0009) and read back unchanged.
    fetched_by_rule = {finding["rule_id"]: finding for finding in fetched.json()}
    for rule_id, finding in by_rule.items():
        assert fetched_by_rule[rule_id]["threshold_distances"] == finding["threshold_distances"]

    one = client.get(f"/api/v1/risk/companies/{COMPANY_ID}/rules/RULE-006")
    assert one.status_code == 200
    assert one.json()["rule_id"] == "RULE-006"
    assert one.json()["triggered"] is False

    unknown_rule = client.get(f"/api/v1/risk/companies/{COMPANY_ID}/rules/RULE-999")
    assert unknown_rule.status_code == 404
    assert unknown_rule.json()["error"] == "not_found"

    missing = client.get("/api/v1/risk/companies/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["error"] == "not_found"


def test_risk_refuses_an_invalid_statement(
    m4_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A statement that fails validation never reaches a rule; RULE-008 fires on it."""
    client, testing_session = m4_env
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

    response = client.post(f"/api/v1/risk/companies/{COMPANY_ID}")
    assert response.status_code == 201
    body = response.json()
    assert len(body["findings"]) == 8
    # The invalid 2025 period is refused: every finding is for 2024-09-30.
    assert {finding["period_end"] for finding in body["findings"]} == {"2024-09-30"}
    by_rule = {finding["rule_id"]: finding for finding in body["findings"]}
    assert by_rule["RULE-008"]["triggered"] is True
    assert "FR-3 validation did not pass" in by_rule["RULE-008"]["reason"]


def test_risk_company_with_no_statements_is_422(
    m4_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A company with no validated statements has no period to attach a finding to."""
    client, testing_session = m4_env
    with testing_session() as db:
        _seed_company(db, with_statements=False)

    response = client.post(f"/api/v1/risk/companies/{COMPANY_ID}")
    assert response.status_code == 422
    assert response.json()["error"] == "insufficient_data"
    assert response.json()["message_ur"]


def test_persisted_finding_rows_are_immutable_and_superseded_not_edited(
    m4_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """A second run writes new rows under a new snapshot; old rows cannot be edited."""
    client, testing_session = m4_env
    with testing_session() as db:
        _seed_company(db)
        validate_company(db, COMPANY_ID)

    first = client.post(f"/api/v1/risk/companies/{COMPANY_ID}")
    second = client.post(f"/api/v1/risk/companies/{COMPANY_ID}")
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["snapshot_id"] != second.json()["snapshot_id"]

    with testing_session() as db:
        rows = list(db.scalars(select(RiskFindingRow)).all())
        assert len(rows) == 16
        saved = db.get(RiskFindingRow, rows[0].id)
        assert saved is not None
        saved.reason = "edited reason"
        with pytest.raises(ImmutabilityError):
            db.flush()
        db.rollback()


def test_interleaved_m3_and_m4_runs_each_read_back_their_own_latest(
    m4_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """M3 and M4 share the analysis_snapshots table: a later run of one module
    must not hide the other module's latest run from its own read-back."""
    client, testing_session = m4_env
    with testing_session() as db:
        _seed_company(db)
        report = validate_company(db, COMPANY_ID)
        assert report.passed is True

    analysis = client.post(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert analysis.status_code == 201
    assert len(analysis.json()["results"]) == 78

    risk = client.post(f"/api/v1/risk/companies/{COMPANY_ID}")
    assert risk.status_code == 201
    assert len(risk.json()["findings"]) == 8

    # The M4 run must not hide the M3 run: analysis read-back still finds it.
    fetched_analysis = client.get(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert fetched_analysis.status_code == 200
    assert len(fetched_analysis.json()) == 78

    # And a later M3 run must not hide the M4 run either.
    again = client.post(f"/api/v1/analysis/companies/{COMPANY_ID}")
    assert again.status_code == 201
    fetched_risk = client.get(f"/api/v1/risk/companies/{COMPANY_ID}")
    assert fetched_risk.status_code == 200
    assert len(fetched_risk.json()) == 8


def test_evaluate_rule_with_broken_config_raises_not_not_found(
    m4_env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A config error while loading thresholds propagates (a 500 at the HTTP
    layer via the catch-all handler), never misreported as not_found: the
    unknown-rule check happens before inputs are loaded. (Asserted at the
    api level because the fixture's TestClient re-raises server exceptions.)"""
    _, testing_session = m4_env
    with testing_session() as db:
        _seed_company(db)
        report = validate_company(db, COMPANY_ID)
        assert report.passed is True

        def _broken_load_thresholds() -> object:
            raise ValueError("risk_rules.yaml is missing rule(s): ['RULE-001']")

        monkeypatch.setattr("app.modules.m4_risk.api.load_thresholds", _broken_load_thresholds)
        with pytest.raises(ValueError, match="risk_rules.yaml is missing"):
            risk_api.evaluate_rule(db, COMPANY_ID, "RULE-001")
