"""Integration tests for M2 canonical schema, 0002 migration, Decimal/UTC, and immutability."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Numeric, create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import settings
from app.modules.m2_validation.api import ImmutabilityError
from app.modules.m2_validation.models import (
    AnalysisSnapshotRow,
    CompanyRow,
    EvidenceRecordRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    MetricResultRow,
    PeerComparisonRow,
    PriceBarRow,
    RiskFindingRow,
)

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
STEP1_TABLES = {
    "markets",
    "exchanges",
    "companies",
    "instruments",
    "financial_statements",
    "price_bars",
    "analysis_snapshots",
    "evidence_records",
    "metric_results",
    "risk_findings",
    "peer_comparisons",
}
M11_TABLES = {"users", "user_sessions", "one_time_tokens", "login_audit"}


def test_alembic_0002_upgrade_downgrade_upgrade_cycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """0002_m2_canonical_model upgrades, downgrades cleanly to 0001, and re-upgrades."""
    db_file = tmp_path / "m2_migration_cycle.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    tables_after_up = set(inspect(engine).get_table_names())
    assert STEP1_TABLES.issubset(tables_after_up)
    assert M11_TABLES.issubset(tables_after_up)

    # Verify Decimal column precisions and constraints on key tables
    price_cols = {c["name"]: c for c in inspect(engine).get_columns("price_bars")}
    assert isinstance(price_cols["close"]["type"], Numeric)
    # RM-04 precision review (migration 0013): OHLC Numeric(28,8),
    # metric values Numeric(38,12) — no silent rounding of exact figures.
    assert price_cols["close"]["type"].precision == 28
    assert price_cols["close"]["type"].scale == 8

    metric_cols = {c["name"]: c for c in inspect(engine).get_columns("metric_results")}
    assert isinstance(metric_cols["value"]["type"], Numeric)
    assert metric_cols["value"]["type"].precision == 38
    assert metric_cols["value"]["type"].scale == 12

    # Downgrade to 0001 leaves M11 untouched and removes all Step 1 tables
    command.downgrade(alembic_cfg, "0001_m11_accounts")
    tables_after_down = set(inspect(engine).get_table_names())
    assert STEP1_TABLES.isdisjoint(tables_after_down)
    assert M11_TABLES.issubset(tables_after_down)

    # Re-upgrade cleanly
    command.upgrade(alembic_cfg, "head")
    tables_after_reup = set(inspect(engine).get_table_names())
    assert STEP1_TABLES.issubset(tables_after_reup)
    engine.dispose()


def test_alembic_0004_upgrade_downgrade_upgrade_cycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """0004_m6_reports upgrades, downgrades cleanly to 0003, and re-upgrades."""
    db_file = tmp_path / "m6_migration_cycle.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    assert "reports" in set(inspect(engine).get_table_names())
    report_cols = {c["name"]: c for c in inspect(engine).get_columns("reports")}
    assert set(report_cols) == {
        "id",
        "company_id",
        "report_json",
        "created_at",
        "integrity_hash",
        "provenance_state",
    }

    # Downgrade to 0003 removes the reports table and leaves the rest alone
    command.downgrade(alembic_cfg, "0003_m2_validation_outcomes")
    tables_after_down = set(inspect(engine).get_table_names())
    assert "reports" not in tables_after_down
    assert STEP1_TABLES.issubset(tables_after_down)

    # Re-upgrade cleanly
    command.upgrade(alembic_cfg, "head")
    assert "reports" in set(inspect(engine).get_table_names())
    engine.dispose()


def test_alembic_0005_upgrade_downgrade_upgrade_cycle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """0005_m8_assistant_history upgrades, downgrades cleanly to 0004, and re-upgrades."""
    db_file = tmp_path / "m8_migration_cycle.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(db_url)
    assert "assistant_history" in set(inspect(engine).get_table_names())
    assert "assistant_conversations" in set(inspect(engine).get_table_names())
    history_cols = {c["name"]: c for c in inspect(engine).get_columns("assistant_history")}
    assert set(history_cols) == {
        "id",
        "user_id",
        "company_id",
        "conversation_id",
        "question",
        "input_method",
        "language",
        "answer_json",
        "created_at",
    }

    # Downgrade to 0004 removes the assistant_history table and leaves the rest alone
    command.downgrade(alembic_cfg, "0004_m6_reports")
    tables_after_down = set(inspect(engine).get_table_names())
    assert "assistant_history" not in tables_after_down
    assert "reports" in tables_after_down
    assert STEP1_TABLES.issubset(tables_after_down)

    # Re-upgrade cleanly
    command.upgrade(alembic_cfg, "head")
    assert "assistant_history" in set(inspect(engine).get_table_names())
    engine.dispose()


def test_canonical_schema_supports_multi_market_fiscal_ends_and_immutability(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Persists synthetic canonical entities, enforces constraints and snapshot immutability."""
    db_file = tmp_path / "m2_canonical.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url)
    now = datetime(2026, 12, 6, 12, 0, 0, tzinfo=UTC)

    with Session(engine) as db:
        db.add(MarketRow(code="XX", name="Synthetic Market", currency="USD", created_at=now))
        db.add(ExchangeRow(mic="XSYN", name="Synthetic Exchange", market_code="XX", created_at=now))
        # Multiple sectors and fiscal year-ends (e.g. Sep, Dec)
        db.add(
            CompanyRow(
                id="comp-syn-tech",
                name="Test Synthetic Tech",
                sector="Technology",
                market_code="XX",
                fiscal_year_end_month=9,
                external_ids={"synthetic": "1"},
                created_at=now,
            )
        )
        db.add(
            CompanyRow(
                id="comp-syn-fin",
                name="Test Synthetic Bank",
                sector="Financials",
                market_code="XX",
                fiscal_year_end_month=12,
                external_ids={"synthetic": "2"},
                created_at=now,
            )
        )
        db.add(
            InstrumentRow(
                id="inst-syn-1",
                company_id="comp-syn-tech",
                ticker="TEST",
                exchange_mic="XSYN",
                currency="USD",
                created_at=now,
            )
        )
        db.add(
            FinancialStatementRow(
                id="stmt-syn-1",
                company_id="comp-syn-tech",
                filing_type="10-K",
                period_end=date(2026, 9, 30),
                period_type="annual",
                currency="USD",
                provider="SYNTHETIC",
                filing_reference="SYN-10K-2026",
                filed_at=now,
                items={"revenue": "1000.0000"},
                created_at=now,
            )
        )
        db.add(
            PriceBarRow(
                id="pb-syn-1",
                instrument_id="inst-syn-1",
                company_id="comp-syn-tech",
                trade_date=date(2026, 12, 4),
                currency="USD",
                open=Decimal("10.0000"),
                high=Decimal("11.2500"),
                low=Decimal("9.5000"),
                close=Decimal("10.7500"),
                volume=100,
                provider="SYNTHETIC",
                created_at=now,
            )
        )
        snap = AnalysisSnapshotRow(
            id="snap-syn-1",
            company_id="comp-syn-tech",
            schema_version="1.0.0",
            contract_version="1.0.0",
            created_at=now,
        )
        ev = EvidenceRecordRow(
            id="ev-syn-1",
            snapshot_id="snap-syn-1",
            source="SYNTHETIC",
            filing_or_field="SYN-10K-2026",
            formula="provider value",
            inputs={"revenue": "1000.0000"},
            timestamp=now,
            version="1.0.0",
            result="0.120000",
            output_label="system_calculated",
            contract_version="1.0.0",
            created_at=now,
        )
        metric_computed = MetricResultRow(
            id="mr-syn-1",
            snapshot_id="snap-syn-1",
            company_id="comp-syn-tech",
            evidence_id="ev-syn-1",
            metric_id="MET-005",
            name="Net margin",
            period_end=date(2026, 9, 30),
            status="computed",
            value=Decimal("0.120000"),
            unit="ratio",
            reason="",
            version="1.0.0",
            created_at=now,
        )
        metric_na = MetricResultRow(
            id="mr-syn-2",
            snapshot_id="snap-syn-1",
            company_id="comp-syn-fin",
            evidence_id="ev-syn-1",
            metric_id="MET-025",
            name="Altman Z-Score",
            period_end=date(2026, 12, 31),
            status="not_applicable",
            value=None,
            unit="",
            reason="Does not apply to financial firms.",
            version="1.0.0",
            created_at=now,
        )
        risk = RiskFindingRow(
            id="rf-syn-1",
            snapshot_id="snap-syn-1",
            company_id="comp-syn-tech",
            evidence_id="ev-syn-1",
            rule_id="RULE-002",
            name="Profitability risk",
            period_end=date(2026, 9, 30),
            label="neutral_observation",
            triggered=False,
            threshold_version="0.1.0-provisional",
            affected_periods=["2026-09-30"],
            reason="Synthetic neutral observation.",
            created_at=now,
        )
        peer = PeerComparisonRow(
            id="pc-syn-1",
            snapshot_id="snap-syn-1",
            target_company_id="comp-syn-tech",
            evidence_id="ev-syn-1",
            metric_id="MET-005",
            name="Net margin",
            target_position="at_median",
            peer_median=Decimal("0.120000"),
            peer_min=Decimal("0.100000"),
            peer_max=Decimal("0.140000"),
            status="comparable",
            reason="",
            fiscal_year_mismatch_flagged=True,
            peer_company_ids=["comp-syn-fin"],
            peer_values=[{"company_id": "comp-syn-fin", "value": "0.120000"}],
            created_at=now,
        )
        db.add_all([snap, ev, metric_computed, metric_na, risk, peer])
        db.commit()

        bar_loaded = db.scalars(select(PriceBarRow)).one()
        assert isinstance(bar_loaded.close, Decimal)
        assert bar_loaded.close == Decimal("10.7500")

        # Unique ticker + exchange constraint enforced
        db.add(
            InstrumentRow(
                id="inst-syn-dup",
                company_id="comp-syn-tech",
                ticker="TEST",
                exchange_mic="XSYN",
                currency="USD",
                created_at=now,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Immutability: updating saved AnalysisSnapshotRow or MetricResultRow fails
        saved_snap = db.get(AnalysisSnapshotRow, "snap-syn-1")
        assert saved_snap is not None
        saved_snap.schema_version = "2.0.0"
        with pytest.raises(ImmutabilityError):
            db.flush()
        db.rollback()

        saved_metric = db.get(MetricResultRow, "mr-syn-1")
        assert saved_metric is not None
        saved_metric.value = Decimal("0.990000")
        with pytest.raises(ImmutabilityError):
            db.flush()
        db.rollback()

    engine.dispose()
