# m3_analysis — database repository: persist and read metric results (FR-4, FR-9).

"""M3 metric-result persistence via SQLAlchemy Core reflection.

Reflecting the Step 1 tables avoids duplicating their ORM models and respects the
api.py-only boundary (m3 never imports m2_validation.models). Inserts only, never
updates: metric results are immutable once written (D5).
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal, cast
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.orm import Session

from app.contracts.evidence import Evidence, OutputLabel
from app.contracts.metrics import MetricResult, MetricStatus
from app.core.decimal_precision import normalize_decimal, validate_decimal_fits
from app.modules.m3_analysis.domain.trends import attach_trend

_M3_TABLE_NAMES = ("analysis_snapshots", "evidence_records", "metric_results")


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
    tables = {name: sa.Table(name, metadata, autoload_with=engine) for name in _M3_TABLE_NAMES}
    return tables


def save_metric_results(db: Session, company_id: str, results: Sequence[MetricResult]) -> str:
    """Persist one run of metric results under a new snapshot id; never edits rows.

    Evidence and metric rows go in as two bulk multi-row inserts (one
    executemany per table), not one single-row insert per result.
    """
    # Explicit capacity validation (AUD-012/025): contract-valid evidence
    # must round-trip at max size, and a metric value must fit
    # Numeric(38,12) exactly — never silently rounded by the database.
    for result in results:
        evidence = result.evidence
        for field_name, text_value, limit in (
            ("evidence.source", evidence.source, 1000),
            ("evidence.filing_or_field", evidence.filing_or_field, 1000),
            ("evidence.version", evidence.version, 256),
            ("evidence.formula", evidence.formula, 10000),
            ("evidence.result", evidence.result, 10000),
        ):
            if len(text_value) > limit:
                raise ValueError(f"{field_name} exceeds {limit} characters")
        if result.value is not None:
            validate_decimal_fits(
                result.value, precision=38, scale=12, field=f"metric {result.metric_id} value"
            )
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
    if results:
        evidence_values: list[dict[str, object]] = []
        metric_values: list[dict[str, object]] = []
        for result in results:
            evidence_id = str(uuid4())
            evidence_values.append(
                {
                    "id": evidence_id,
                    "snapshot_id": snapshot_id,
                    "source": result.evidence.source,
                    "filing_or_field": result.evidence.filing_or_field,
                    "formula": result.evidence.formula,
                    "inputs": dict(result.evidence.inputs),
                    "timestamp": _ensure_utc(result.evidence.timestamp),
                    "version": result.evidence.version,
                    "result": result.evidence.result,
                    "output_label": result.evidence.output_label,
                    "contract_version": result.evidence.contract_version,
                    "created_at": now,
                }
            )
            metric_values.append(
                {
                    "id": str(uuid4()),
                    "snapshot_id": snapshot_id,
                    "company_id": company_id,
                    "evidence_id": evidence_id,
                    "metric_id": result.metric_id,
                    "name": result.name,
                    "period_end": result.period_end,
                    "status": result.status,
                    "value": result.value,
                    "unit": result.unit,
                    "reason": result.reason,
                    "version": result.version,
                    "created_at": now,
                }
            )
            # Period identity columns (0012/0013); absent on a
            # pre-migration table, where the row honestly has none.
            metric_columns = tables["metric_results"].c
            if "period_type" in metric_columns:
                metric_values[-1]["period_type"] = result.period_type
            if "duration_kind" in metric_columns:
                metric_values[-1]["duration_kind"] = result.duration_kind
        db.execute(tables["evidence_records"].insert(), evidence_values)
        db.execute(tables["metric_results"].insert(), metric_values)
    db.commit()
    return snapshot_id


def _row_to_metric_result(metric_row: RowMapping, evidence_row: RowMapping) -> MetricResult:
    """Rebuild a MetricResult contract from its stored row and evidence row."""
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
    value = metric_row["value"]
    return MetricResult(
        metric_id=str(metric_row["metric_id"]),
        name=str(metric_row["name"]),
        company_id=str(metric_row["company_id"]),
        period_end=cast(date, metric_row["period_end"]),
        status=cast(MetricStatus, str(metric_row["status"])),
        value=normalize_decimal(Decimal(str(value))) if value is not None else None,
        unit=str(metric_row["unit"]),
        reason=str(metric_row["reason"]),
        version=str(metric_row["version"]),
        evidence=evidence,
        period_type=(
            cast("Literal['annual', 'quarterly'] | None", metric_row["period_type"])
            if "period_type" in metric_row
            else None
        ),
        duration_kind=(
            cast(
                "Literal['annual', 'quarterly', 'cumulative', 'point_in_time'] | None",
                metric_row["duration_kind"],
            )
            if "duration_kind" in metric_row
            else None
        ),
    )


def get_latest_metric_result(db: Session, company_id: str, metric_id: str) -> MetricResult | None:
    """Return the latest-period result for one metric, filtered at the DB level.

    m-P12: the previous read loaded the whole latest run (all 26 metrics,
    all periods, all evidence rows) and filtered in Python. This query
    selects only this metric's rows from the latest snapshot — at most two
    rows (latest + previous period, so the trend can be re-derived exactly
    as `list_latest_metric_results` does) plus their evidence rows.

    The latest snapshot is the same one `list_latest_metric_results`
    uses (the newest snapshot holding any metric results), so a metric
    absent from the latest run is None here exactly as it was missing
    there — never silently answered from an older run.
    """
    tables = _get_tables(db)
    snapshots = tables["analysis_snapshots"]
    metric_results = tables["metric_results"]
    evidence_records = tables["evidence_records"]
    latest_snapshot_id = db.scalar(
        sa.select(snapshots.c.id)
        .where(
            snapshots.c.company_id == company_id,
            sa.exists(
                sa.select(metric_results.c.id).where(metric_results.c.snapshot_id == snapshots.c.id)
            ),
        )
        .order_by(snapshots.c.created_at.desc(), snapshots.c.id.desc())
        .limit(1)
    )
    if latest_snapshot_id is None:
        return None
    # Annual, quarterly and cumulative rows for one metric coexist in a
    # snapshot; the trend predecessor must share the latest row's exact
    # period identity, so fetch the metric's rows and match in Python
    # (bounded by periods in one snapshot, still one query).
    metric_rows = list(
        db.execute(
            sa.select(metric_results)
            .where(
                metric_results.c.snapshot_id == latest_snapshot_id,
                metric_results.c.metric_id == metric_id,
            )
            .order_by(metric_results.c.period_end.desc())
        ).mappings()
    )
    if not metric_rows:
        return None
    evidence_rows = db.execute(
        sa.select(evidence_records).where(
            evidence_records.c.id.in_([row["evidence_id"] for row in metric_rows])
        )
    ).mappings()
    evidence_by_id = {row["id"]: row for row in evidence_rows}
    results = [
        _row_to_metric_result(row, evidence_by_id[row["evidence_id"]]) for row in metric_rows
    ]
    # Deterministic singular read when identities share the newest
    # period_end: the longest stated duration wins (annual, then
    # cumulative, quarterly, point-in-time), and legacy unknown identity
    # never beats a known identity. Trends still require exact identity.
    duration_rank = {"annual": 4, "cumulative": 3, "quarterly": 2, "point_in_time": 1}
    results.sort(
        key=lambda result: (
            result.period_end,
            duration_rank.get(result.duration_kind or "", 0),
            result.period_type or "",
        ),
        reverse=True,
    )
    latest = results[0]
    for candidate in results[1:]:
        if (
            candidate.period_type == latest.period_type
            and candidate.duration_kind == latest.duration_kind
            and candidate.period_end < latest.period_end
        ):
            return attach_trend(latest, candidate)
    return latest


def list_latest_metric_results(db: Session, company_id: str) -> list[MetricResult]:
    """Return the most recent persisted run of metric results for `company_id`.

    The latest snapshot that holds metric results: other modules share the
    analysis_snapshots table, so the newest snapshot overall may belong to
    another module's run and must never hide this module's latest run.
    """
    tables = _get_tables(db)
    snapshots = tables["analysis_snapshots"]
    metric_results = tables["metric_results"]
    evidence_records = tables["evidence_records"]
    latest_snapshot_id = db.scalar(
        sa.select(snapshots.c.id)
        .where(
            snapshots.c.company_id == company_id,
            sa.exists(
                sa.select(metric_results.c.id).where(metric_results.c.snapshot_id == snapshots.c.id)
            ),
        )
        .order_by(snapshots.c.created_at.desc(), snapshots.c.id.desc())
        .limit(1)
    )
    if latest_snapshot_id is None:
        return []
    metric_rows = db.execute(
        sa.select(metric_results)
        .where(metric_results.c.snapshot_id == latest_snapshot_id)
        .order_by(metric_results.c.period_end.desc(), metric_results.c.metric_id.asc())
    ).mappings()
    evidence_rows = db.execute(
        sa.select(evidence_records).where(evidence_records.c.snapshot_id == latest_snapshot_id)
    ).mappings()
    evidence_by_id = {row["id"]: row for row in evidence_rows}
    results = [
        _row_to_metric_result(row, evidence_by_id[row["evidence_id"]]) for row in metric_rows
    ]
    # Trends are derived at calculation time, not stored: re-derive them here from
    # the previous period's row in the same snapshot so reads match calculations.
    # Trends stay strictly within one (metric, period_type, duration)
    # identity: annual, quarterly, cumulative and legacy-unknown rows
    # for the same period_end never trend against each other (AUD-008).
    by_identity: dict[tuple[str, str | None, str | None], list[MetricResult]] = {}
    for result in results:
        by_identity.setdefault(
            (result.metric_id, result.period_type, result.duration_kind), []
        ).append(result)
    trended: dict[tuple[str, str | None, str | None, object], MetricResult] = {}
    for identity, group in by_identity.items():
        previous: MetricResult | None = None
        for result in sorted(group, key=lambda r: r.period_end):
            key = (*identity, result.period_end)
            trended[key] = attach_trend(result, previous)
            previous = trended[key]
    return [trended[(r.metric_id, r.period_type, r.duration_kind, r.period_end)] for r in results]
