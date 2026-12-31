# m5_peers — database repository: sector listing, ticker lookup, persistence (FR-7, FR-8, FR-9).

"""M5 peer persistence via SQLAlchemy Core reflection.

Reflecting the Step 1 tables avoids duplicating their ORM models and respects
the api.py-only boundary (m5 never imports m2_validation.models). Inserts
only, never updates: comparisons are immutable once written (D5). A new run
writes new rows under a new snapshot id (the comparison id).
"""

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import cast
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.orm import Session

from app.contracts.canonical import Company
from app.contracts.evidence import Evidence, OutputLabel
from app.contracts.peers import (
    PeerCohortMember,
    PeerComparison,
    PeerMetricComparison,
    PeerValue,
)
from app.core.decimal_precision import normalize_decimal, validate_decimal_fits

_M5_TABLE_NAMES = (
    "analysis_snapshots",
    "companies",
    "evidence_records",
    "instruments",
    "peer_comparisons",
)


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
    tables = {name: sa.Table(name, metadata, autoload_with=engine) for name in _M5_TABLE_NAMES}
    return tables


def list_sector_companies(db: Session, sector: str, *, exclude_company_id: str) -> list[Company]:
    """Return every stored company in `sector` except the target, by id order."""
    tables = _get_tables(db)
    companies = tables["companies"]
    rows = db.execute(
        sa.select(companies)
        .where(companies.c.sector == sector, companies.c.id != exclude_company_id)
        .order_by(companies.c.id.asc())
    ).mappings()
    return [
        Company(
            company_id=str(row["id"]),
            name=str(row["name"]),
            sector=str(row["sector"]),
            market_code=str(row["market_code"]),
            fiscal_year_end_month=int(row["fiscal_year_end_month"]),
            external_ids=cast(dict[str, str], row["external_ids"]),
        )
        for row in rows
    ]


def list_all_companies(db: Session) -> list[Company]:
    """Return every stored company by id order (automatic cohort input)."""
    tables = _get_tables(db)
    companies = tables["companies"]
    rows = db.execute(sa.select(companies).order_by(companies.c.id.asc())).mappings()
    return [
        Company(
            company_id=str(row["id"]),
            name=str(row["name"]),
            sector=str(row["sector"]),
            market_code=str(row["market_code"]),
            fiscal_year_end_month=int(row["fiscal_year_end_month"]),
            external_ids=cast(dict[str, str], row["external_ids"]),
        )
        for row in rows
    ]


def get_ticker(db: Session, company_id: str) -> str | None:
    """Return the first stored instrument ticker for `company_id`, if any."""
    tables = _get_tables(db)
    instruments = tables["instruments"]
    row = db.execute(
        sa.select(instruments.c.ticker)
        .where(instruments.c.company_id == company_id)
        .order_by(instruments.c.id.asc())
        .limit(1)
    ).first()
    return str(row[0]) if row is not None else None


def _peer_value_to_json(value: PeerValue) -> dict[str, object]:
    """Serialise one PeerValue for the JSON `peer_values` column (RM-07 identity)."""
    return {
        "company_id": value.company_id,
        "ticker": value.ticker,
        "period_end": value.period_end.isoformat() if value.period_end else None,
        "price_date": value.price_date.isoformat() if value.price_date else None,
        "value": str(value.value) if value.value is not None else None,
        "status": value.status,
        "reason": value.reason,
        "sector": value.sector,
        "period_type": value.period_type,
        "duration_kind": value.duration_kind,
        "unit": value.unit,
        "formula_version": value.formula_version,
        "fiscal_year_end_month": value.fiscal_year_end_month,
        "market_code": value.market_code,
        "currency": value.currency,
        "statement_version": value.statement_version,
        "flags": list(value.flags),
    }


def _peer_value_from_json(data: dict[str, object]) -> PeerValue:
    """Rebuild one PeerValue from its stored JSON form (legacy keys optional)."""
    raw_value = data.get("value")
    raw_price_date = data.get("price_date")
    raw_period_end = data.get("period_end")
    raw_month = data.get("fiscal_year_end_month")
    raw_flags = data.get("flags")
    raw_version = data.get("statement_version")
    return PeerValue(
        company_id=str(data["company_id"]),
        ticker=str(data["ticker"]),
        period_end=date.fromisoformat(str(raw_period_end)) if raw_period_end else None,
        price_date=date.fromisoformat(str(raw_price_date)) if raw_price_date else None,
        value=Decimal(str(raw_value)) if raw_value is not None else None,
        status=cast(str, data["status"]),  # type: ignore[arg-type]
        reason=str(data.get("reason") or ""),
        sector=str(data.get("sector") or ""),
        period_type=str(data["period_type"]) if data.get("period_type") else None,
        duration_kind=str(data["duration_kind"]) if data.get("duration_kind") else None,
        unit=str(data.get("unit") or ""),
        formula_version=str(data.get("formula_version") or ""),
        fiscal_year_end_month=int(raw_month) if isinstance(raw_month, int) else None,
        market_code=str(data.get("market_code") or ""),
        currency=str(data.get("currency") or ""),
        statement_version=int(raw_version) if isinstance(raw_version, int) else None,
        flags=[str(flag) for flag in raw_flags] if isinstance(raw_flags, list) else [],
    )


def save_comparison(db: Session, comparison: PeerComparison) -> str:
    """Persist one comparison run under its comparison id; never edits rows."""
    for metric in comparison.comparisons:
        for field_name, value in (
            ("peer_median", metric.peer_median),
            ("peer_min", metric.peer_min),
            ("peer_max", metric.peer_max),
        ):
            if value is not None:
                validate_decimal_fits(
                    value,
                    precision=38,
                    scale=12,
                    field=f"peer {metric.metric_id} {field_name}",
                )
    tables = _get_tables(db)
    snapshot_id = comparison.comparison_id
    now = _utc_now()
    db.execute(
        tables["analysis_snapshots"]
        .insert()
        .values(
            id=snapshot_id,
            company_id=comparison.target_company_id,
            schema_version="1.0.0",
            contract_version="1.0.0",
            created_at=now,
        )
    )
    for metric in comparison.comparisons:
        evidence_id = str(uuid4())
        db.execute(
            tables["evidence_records"]
            .insert()
            .values(
                id=evidence_id,
                snapshot_id=snapshot_id,
                source=metric.evidence.source,
                filing_or_field=metric.evidence.filing_or_field,
                formula=metric.evidence.formula,
                inputs=dict(metric.evidence.inputs),
                timestamp=_ensure_utc(metric.evidence.timestamp),
                version=metric.evidence.version,
                result=metric.evidence.result,
                output_label=metric.evidence.output_label,
                contract_version=metric.evidence.contract_version,
                created_at=now,
            )
        )
        db.execute(
            tables["peer_comparisons"]
            .insert()
            .values(
                id=str(uuid4()),
                snapshot_id=snapshot_id,
                target_company_id=comparison.target_company_id,
                evidence_id=evidence_id,
                metric_id=metric.metric_id,
                name=metric.name,
                target_position=metric.target_position,
                peer_median=metric.peer_median,
                peer_min=metric.peer_min,
                peer_max=metric.peer_max,
                status=metric.status,
                reason=metric.reason,
                fiscal_year_mismatch_flagged=metric.fiscal_year_mismatch_flagged,
                peer_company_ids=list(comparison.peer_company_ids),
                peer_values=[_peer_value_to_json(value) for value in metric.peer_values],
                created_at=now,
            )
        )
    db.commit()
    return snapshot_id


def _row_to_metric_comparison(
    comparison_row: RowMapping, evidence_row: RowMapping, target_company_id: str
) -> PeerMetricComparison:
    """Rebuild a PeerMetricComparison from its stored row and evidence row."""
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
    return PeerMetricComparison(
        metric_id=str(comparison_row["metric_id"]),
        name=str(comparison_row["name"]),
        target_company_id=target_company_id,
        target_position=cast(str, comparison_row["target_position"]),  # type: ignore[arg-type]
        peer_median=(
            normalize_decimal(Decimal(str(comparison_row["peer_median"])))
            if comparison_row["peer_median"] is not None
            else None
        ),
        peer_min=(
            normalize_decimal(Decimal(str(comparison_row["peer_min"])))
            if comparison_row["peer_min"] is not None
            else None
        ),
        peer_max=(
            normalize_decimal(Decimal(str(comparison_row["peer_max"])))
            if comparison_row["peer_max"] is not None
            else None
        ),
        status=cast(str, comparison_row["status"]),  # type: ignore[arg-type]
        reason=str(comparison_row["reason"]),
        fiscal_year_mismatch_flagged=bool(comparison_row["fiscal_year_mismatch_flagged"]),
        eligible_peer_count=int(evidence.inputs.get("eligible_peer_count", "0") or 0),
        excluded_peer_count=int(evidence.inputs.get("excluded_peer_count", "0") or 0),
        min_peers=int(evidence.inputs.get("threshold:min_peers", "0") or 0),
        target_value=(
            Decimal(evidence.inputs["target_value"])
            if evidence.inputs.get("target_value") not in (None, "not available")
            else None
        ),
        difference_from_median=(
            Decimal(evidence.inputs["difference"])
            if evidence.inputs.get("difference") not in (None, "not available")
            else None
        ),
        peer_values=[
            _peer_value_from_json(item)
            for item in cast(Sequence[dict[str, object]], comparison_row["peer_values"])
        ],
        normalization=evidence.inputs.get("normalization", ""),
        driver_note=evidence.inputs.get("driver_note", ""),
        evidence=evidence,
    )


def list_latest_comparison(db: Session, company_id: str) -> PeerComparison | None:
    """Return the most recent persisted comparison for `company_id`, or None.

    The latest snapshot that holds peer rows: other modules share the
    analysis_snapshots table, so the newest snapshot overall may belong to
    another module's run and must never hide this module's latest run.
    """
    tables = _get_tables(db)
    snapshots = tables["analysis_snapshots"]
    peer_comparisons = tables["peer_comparisons"]
    evidence_records = tables["evidence_records"]
    latest_snapshot_id = db.scalar(
        sa.select(snapshots.c.id)
        .where(
            snapshots.c.company_id == company_id,
            sa.exists(
                sa.select(peer_comparisons.c.id).where(
                    peer_comparisons.c.snapshot_id == snapshots.c.id
                )
            ),
        )
        .order_by(snapshots.c.created_at.desc(), snapshots.c.id.desc())
        .limit(1)
    )
    if latest_snapshot_id is None:
        return None
    comparison_rows = db.execute(
        sa.select(peer_comparisons)
        .where(peer_comparisons.c.snapshot_id == latest_snapshot_id)
        .order_by(peer_comparisons.c.metric_id.asc())
    ).mappings()
    rows = list(comparison_rows)
    if not rows:
        return None
    evidence_rows = db.execute(
        sa.select(evidence_records).where(evidence_records.c.snapshot_id == latest_snapshot_id)
    ).mappings()
    evidence_by_id = {row["id"]: row for row in evidence_rows}
    peer_ids = cast(list[str], rows[0]["peer_company_ids"])
    created_at = _ensure_utc(cast(datetime, rows[0]["created_at"]))
    comparisons = [
        _row_to_metric_comparison(row, evidence_by_id[row["evidence_id"]], company_id)
        for row in rows
    ]
    # Selection provenance was frozen in Evidence inputs at run time;
    # snapshots stored before Phase 05 honestly read back as unknown.
    first_inputs = comparisons[0].evidence.inputs if comparisons else {}
    selection = first_inputs.get("selection_mode", "unknown")
    cohort: list[PeerCohortMember] = []
    cohort_json = first_inputs.get("cohort_json", "")
    if cohort_json:
        try:
            cohort = [PeerCohortMember.model_validate(item) for item in json.loads(cohort_json)]
        except (ValueError, TypeError):
            cohort = []
    return PeerComparison(
        comparison_id=str(latest_snapshot_id),
        target_company_id=company_id,
        peer_company_ids=[str(peer_id) for peer_id in peer_ids],
        comparisons=comparisons,
        created_at=created_at,
        selection_mode=selection if selection in ("manual", "automatic") else "unknown",  # type: ignore[arg-type]
        cohort=cohort,
    )
