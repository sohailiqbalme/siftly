# m4_risk — database repository: persist and read risk findings (FR-5, FR-9).

"""M4 finding persistence via SQLAlchemy Core reflection.

Reflecting the Step 1 tables avoids duplicating their ORM models and respects
the api.py-only boundary (m4 never imports m2_validation.models). Inserts
only, never updates: findings are immutable once written (D4). A new run
writes new rows under a new snapshot id.
"""

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Literal, cast
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.orm import Session

from app.contracts.evidence import Evidence, OutputLabel
from app.contracts.risk import FindingLabel, FindingStatus, RiskFinding, ThresholdDistance

_M4_TABLE_NAMES = ("analysis_snapshots", "evidence_records", "risk_findings")


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _get_tables(db: Session) -> dict[str, sa.Table]:
    bind = db.get_bind()
    engine = bind.engine if isinstance(bind, Connection) else bind
    # AUD-040: no permanent reflected-table cache. Reflection is fresh on
    # every call so a live migration/DDL change is seen immediately
    # instead of serving a stale table shape for the process lifetime.
    metadata = sa.MetaData()
    tables = {name: sa.Table(name, metadata, autoload_with=engine) for name in _M4_TABLE_NAMES}
    return tables


def save_findings(db: Session, company_id: str, findings: Sequence[RiskFinding]) -> str:
    """Persist one run of risk findings under a new snapshot id; never edits rows."""
    tables = _get_tables(db)
    snapshot_id = str(uuid4())
    now = _utc_now()
    db.execute(
        tables["analysis_snapshots"]
        .insert()
        .values(
            id=snapshot_id,
            company_id=company_id,
            schema_version="1.0.0",
            contract_version="1.0.0",
            created_at=now,
        )
    )
    # AUD-048e: bulk inserts — one executemany per table instead of two
    # round-trips per finding. Evidence rows go first (findings carry
    # their evidence_id), same rows, same single commit.
    evidence_rows: list[dict[str, object]] = []
    finding_rows: list[dict[str, object]] = []
    for finding in findings:
        evidence_id = str(uuid4())
        evidence_rows.append(
            {
                "id": evidence_id,
                "snapshot_id": snapshot_id,
                "source": finding.evidence.source,
                "filing_or_field": finding.evidence.filing_or_field,
                "formula": finding.evidence.formula,
                "inputs": dict(finding.evidence.inputs),
                "timestamp": _ensure_utc(finding.evidence.timestamp),
                "version": finding.evidence.version,
                "result": finding.evidence.result,
                "output_label": finding.evidence.output_label,
                "contract_version": finding.evidence.contract_version,
                "created_at": now,
            }
        )
        finding_values: dict[str, object] = {
            "id": finding.finding_id,
            "snapshot_id": snapshot_id,
            "company_id": company_id,
            "evidence_id": evidence_id,
            "rule_id": finding.rule_id,
            "name": finding.name,
            "period_end": finding.period_end,
            "label": finding.label,
            "triggered": finding.triggered,
            "threshold_version": finding.threshold_version,
            "affected_periods": [period.isoformat() for period in finding.affected_periods],
            "reason": finding.reason,
            "created_at": now,
        }
        if "period_type" in tables["risk_findings"].c:
            finding_values["period_type"] = finding.period_type
        # T10A distances persist as JSON (migration 0009). A database that
        # has not run 0009 yet is tolerated: the finding still saves, and
        # reads return no distances rather than failing.
        if "threshold_distances" in tables["risk_findings"].c:
            finding_values["threshold_distances"] = [
                distance.model_dump(mode="json") for distance in finding.threshold_distances
            ]
        finding_rows.append(finding_values)
    if evidence_rows:
        db.execute(tables["evidence_records"].insert(), evidence_rows)
        db.execute(tables["risk_findings"].insert(), finding_rows)
    db.commit()
    return snapshot_id


def _row_to_finding(finding_row: RowMapping, evidence_row: RowMapping) -> RiskFinding:
    """Rebuild a RiskFinding contract from its stored row and evidence row."""
    evidence = Evidence(
        source=str(evidence_row["source"]),
        filing_or_field=str(evidence_row["filing_or_field"]),
        formula=str(evidence_row["formula"]),
        inputs=cast(dict[str, str], evidence_row["inputs"]),
        timestamp=_ensure_utc(cast(datetime, evidence_row["timestamp"])),
        version=str(evidence_row["version"]),
        result=str(evidence_row["result"]),
        output_label=cast(OutputLabel, str(evidence_row["output_label"])),
        contract_version=str(evidence_row["contract_version"]),
    )
    affected = cast(list[str], finding_row["affected_periods"])
    # Pre-0009 databases have no column and pre-T10A rows store NULL:
    # both read back as no distances, never a guessed distance.
    raw_distances = (
        finding_row["threshold_distances"] if "threshold_distances" in finding_row else None
    )
    distances = (
        # JSON-mode validation: stored Decimals travel as strings, and
        # StrictDecimal only parses strings in JSON mode.
        [
            ThresholdDistance.model_validate_json(json.dumps(item))
            for item in cast(list[object], raw_distances)
        ]
        if isinstance(raw_distances, list)
        else []
    )
    return RiskFinding(
        finding_id=str(finding_row["id"]),
        rule_id=str(finding_row["rule_id"]),
        name=str(finding_row["name"]),
        company_id=str(finding_row["company_id"]),
        period_end=cast(date, finding_row["period_end"]),
        period_type=(
            cast("Literal['annual', 'quarterly'] | None", finding_row["period_type"])
            if "period_type" in finding_row
            else None
        ),
        label=cast(FindingLabel, str(finding_row["label"])),
        triggered=bool(finding_row["triggered"]),
        threshold_version=str(finding_row["threshold_version"]),
        affected_periods=[date.fromisoformat(period) for period in affected],
        reason=str(finding_row["reason"]),
        evidence=evidence,
        threshold_distances=distances,
        # Status/duration persist in evidence inputs (RM-07); legacy rows
        # without them read as cannot_judge, never a favourable pass.
        status=cast(
            FindingStatus,
            evidence.inputs.get(
                "finding_status",
                "triggered" if bool(finding_row["triggered"]) else "cannot_judge",
            ),
        ),
        duration_kind=cast(
            "Literal['annual', 'quarterly', 'cumulative', 'point_in_time'] | None",
            evidence.inputs.get("duration_kind"),
        ),
    )


def list_latest_findings(db: Session, company_id: str) -> list[RiskFinding]:
    """Return the most recent persisted run of risk findings for `company_id`.

    The latest snapshot that holds risk findings: other modules share the
    analysis_snapshots table, so the newest snapshot overall may belong to
    another module's run and must never hide this module's latest run.
    """
    tables = _get_tables(db)
    snapshots = tables["analysis_snapshots"]
    risk_findings = tables["risk_findings"]
    evidence_records = tables["evidence_records"]
    latest_snapshot_id = db.scalar(
        sa.select(snapshots.c.id)
        .where(
            snapshots.c.company_id == company_id,
            sa.exists(
                sa.select(risk_findings.c.id).where(risk_findings.c.snapshot_id == snapshots.c.id)
            ),
        )
        .order_by(snapshots.c.created_at.desc(), snapshots.c.id.desc())
        .limit(1)
    )
    if latest_snapshot_id is None:
        return []
    finding_rows = db.execute(
        sa.select(risk_findings)
        .where(risk_findings.c.snapshot_id == latest_snapshot_id)
        .order_by(risk_findings.c.rule_id.asc())
    ).mappings()
    evidence_rows = db.execute(
        sa.select(evidence_records).where(evidence_records.c.snapshot_id == latest_snapshot_id)
    ).mappings()
    evidence_by_id = {row["id"]: row for row in evidence_rows}
    return [_row_to_finding(row, evidence_by_id[row["evidence_id"]]) for row in finding_rows]
