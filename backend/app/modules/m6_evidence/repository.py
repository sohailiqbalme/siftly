# m6_evidence — database repository: persist and read reports (FR-9, FR-10).

"""M6 report persistence via SQLAlchemy Core reflection.

Reflecting the Step 1 tables plus the M6 `reports` table avoids duplicating
their ORM models and respects the api.py-only boundary (m6 never imports
m2_validation.models). Inserts only, never updates: reports are immutable
once written (M6-04). A new run writes new rows under a new snapshot id.
"""

import json
from weakref import WeakKeyDictionary

import sqlalchemy as sa
from sqlalchemy.engine import Connection, Engine, RowMapping
from sqlalchemy.orm import Session

from app.contracts.report import CompanyReport
from app.modules.m6_evidence import models as m6_models

_TABLE_CACHE: WeakKeyDictionary[Engine, dict[str, sa.Table]] = WeakKeyDictionary()
_M6_TABLE_NAMES = ("analysis_snapshots", "reports")


def _get_tables(db: Session) -> dict[str, sa.Table]:
    bind = db.get_bind()
    engine = bind.engine if isinstance(bind, Connection) else bind
    cached = _TABLE_CACHE.get(engine)
    if cached is not None:
        return cached
    metadata = sa.MetaData()
    tables = {name: sa.Table(name, metadata, autoload_with=engine) for name in _M6_TABLE_NAMES}
    _TABLE_CACHE[engine] = tables
    return tables


def _report_to_json(report: CompanyReport) -> dict[str, object]:
    """Serialise a report to a plain JSON-safe dict, Decimals as strings.

    `StrictDecimal` rejects floats, so `model_dump(mode="json")` cannot
    round-trip: Decimals become floats and fail validation on read-back.
    Strings parse back to the exact same Decimal in JSON mode.
    """
    dumped = report.model_dump(mode="python")
    return json.loads(json.dumps(dumped, default=str))  # type: ignore[no-any-return]


def _report_from_json(data: dict[str, object]) -> CompanyReport:
    """Rebuild a report from its stored JSON, Decimal-exact."""
    return CompanyReport.model_validate_json(json.dumps(data))


def save_report(db: Session, report: CompanyReport) -> str:
    """Persist one report run under its report id (also the snapshot id)."""
    # Importing the module's own models registers the ReportRow immutability
    # guard, so an in-place UPDATE of a saved report row raises.
    _ = m6_models.ReportRow
    tables = _get_tables(db)
    db.execute(
        tables["analysis_snapshots"]
        .insert()
        .values(
            id=report.report_id,
            company_id=report.company_id,
            schema_version="1.0.0",
            contract_version="1.0.0",
            created_at=report.created_at,
        )
    )
    db.execute(
        tables["reports"]
        .insert()
        .values(
            id=report.report_id,
            company_id=report.company_id,
            report_json=_report_to_json(report),
            created_at=report.created_at,
        )
    )
    db.commit()
    return report.report_id


def _row_to_report(row: RowMapping) -> CompanyReport:
    """Rebuild a CompanyReport from its stored row."""
    return _report_from_json(row["report_json"])  # type: ignore[arg-type]


def list_latest_report(db: Session, company_id: str) -> CompanyReport | None:
    """Return the most recent persisted report for `company_id`, or None.

    The latest snapshot that holds report rows: other modules share the
    analysis_snapshots table, so the newest snapshot overall may belong to
    another module's run and must never hide this module's latest report.
    """
    tables = _get_tables(db)
    snapshots = tables["analysis_snapshots"]
    reports = tables["reports"]
    latest_snapshot_id = db.scalar(
        sa.select(snapshots.c.id)
        .where(
            snapshots.c.company_id == company_id,
            sa.exists(sa.select(reports.c.id).where(reports.c.id == snapshots.c.id)),
        )
        .order_by(snapshots.c.created_at.desc(), snapshots.c.id.desc())
        .limit(1)
    )
    if latest_snapshot_id is None:
        return None
    row = db.execute(
        sa.select(reports).where(reports.c.id == latest_snapshot_id)
    ).mappings().first()
    if row is None:
        return None
    return _row_to_report(row)


def get_report(db: Session, company_id: str, report_id: str) -> CompanyReport | None:
    """Return one persisted report by id for `company_id`, or None."""
    tables = _get_tables(db)
    reports = tables["reports"]
    row = db.execute(
        sa.select(reports).where(
            reports.c.id == report_id, reports.c.company_id == company_id
        )
    ).mappings().first()
    if row is None:
        return None
    return _row_to_report(row)
