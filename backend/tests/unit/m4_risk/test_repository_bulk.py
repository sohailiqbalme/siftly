# m4_risk — AUD-048e bulk-insert tests for save_findings.
"""One executemany per table, however many findings; rows unchanged."""

from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.contracts.evidence import Evidence
from app.contracts.risk import RiskFinding
from app.modules.m4_risk.repository import list_latest_findings, save_findings

pytestmark = pytest.mark.unit


def _finding(index: int) -> RiskFinding:
    return RiskFinding(
        finding_id=f"finding-{index}",
        rule_id=f"RULE-00{index}",
        name=f"Rule {index}",
        company_id="comp-test",
        period_end=date(2024, 9, 30),
        period_type="annual",
        label="neutral_observation",
        triggered=False,
        threshold_version="test",
        affected_periods=[date(2024, 9, 30)],
        reason="test reason",
        evidence=Evidence(
            source="TEST",
            filing_or_field="test",
            formula="test",
            inputs={},
            timestamp=datetime(2024, 10, 15, tzinfo=UTC),
            version="1.0.0",
            result="neutral observation",
            output_label="system_calculated",
        ),
    )


def _engine() -> sa.engine.Engine:
    engine = sa.create_engine("sqlite://")
    metadata = sa.MetaData()
    sa.Table(
        "analysis_snapshots",
        metadata,
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("company_id", sa.String),
        sa.Column("schema_version", sa.String),
        sa.Column("contract_version", sa.String),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    sa.Table(
        "evidence_records",
        metadata,
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("snapshot_id", sa.String),
        sa.Column("source", sa.String),
        sa.Column("filing_or_field", sa.String),
        sa.Column("formula", sa.String),
        sa.Column("inputs", sa.JSON),
        sa.Column("timestamp", sa.DateTime(timezone=True)),
        sa.Column("version", sa.String),
        sa.Column("result", sa.String),
        sa.Column("output_label", sa.String),
        sa.Column("contract_version", sa.String),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    sa.Table(
        "risk_findings",
        metadata,
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("snapshot_id", sa.String),
        sa.Column("company_id", sa.String),
        sa.Column("evidence_id", sa.String),
        sa.Column("rule_id", sa.String),
        sa.Column("name", sa.String),
        sa.Column("period_end", sa.Date),
        sa.Column("period_type", sa.String),
        sa.Column("label", sa.String),
        sa.Column("triggered", sa.Boolean),
        sa.Column("threshold_version", sa.String),
        sa.Column("affected_periods", sa.JSON),
        sa.Column("threshold_distances", sa.JSON),
        sa.Column("reason", sa.String),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    metadata.create_all(engine)
    return engine


def test_save_findings_bulk_inserts_one_statement_per_table() -> None:
    """AUD-048e: 8 findings = 3 INSERT statements, all rows read back."""
    engine = _engine()
    inserts: list[str] = []

    @sa.event.listens_for(engine, "before_cursor_execute")
    def _count(_conn: object, _cursor: object, statement: str, *_args: object) -> None:
        if statement.lstrip().upper().startswith("INSERT"):
            inserts.append(statement)

    findings = [_finding(i) for i in range(1, 9)]
    with Session(engine) as db:
        snapshot_id = save_findings(db, "comp-test", findings)
        assert snapshot_id
        # snapshot + one evidence executemany + one findings executemany
        assert len(inserts) == 3, inserts
        read_back = list_latest_findings(db, "comp-test")
    assert [f.finding_id for f in read_back] == [f.finding_id for f in findings]
    assert [f.name for f in read_back] == [f.name for f in findings]


def test_save_findings_empty_still_writes_snapshot_only() -> None:
    """No findings: no empty executemany, snapshot row still written."""
    engine = _engine()
    with Session(engine) as db:
        assert save_findings(db, "comp-test", [])
        assert list_latest_findings(db, "comp-test") == []
