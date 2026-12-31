# m6_evidence — database repository: persist and read reports (FR-9, FR-10).

"""M6 report persistence via SQLAlchemy Core reflection.

Reflecting the Step 1 tables plus the M6 `reports` table avoids duplicating
their ORM models and respects the api.py-only boundary (m6 never imports
m2_validation.models). Inserts only, never updates: reports are immutable
once written (M6-04). A new run writes new rows under a new snapshot id.
"""

import json

import sqlalchemy as sa
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.orm import Session

from app.contracts.report import CompanyReport, SavedReportSummary
from app.modules.m6_evidence import models as m6_models

_M6_TABLE_NAMES = ("analysis_snapshots", "reports")


def _get_tables(db: Session) -> dict[str, sa.Table]:
    bind = db.get_bind()
    engine = bind.engine if isinstance(bind, Connection) else bind
    # AUD-040: no permanent reflected-table cache. Reflection is fresh on
    # every call so a live migration/DDL change is seen immediately
    # instead of serving a stale table shape for the process lifetime.
    metadata = sa.MetaData()
    tables = {name: sa.Table(name, metadata, autoload_with=engine) for name in _M6_TABLE_NAMES}
    return tables


def _report_to_json(report: CompanyReport) -> dict[str, object]:
    """Serialise a report to a plain JSON-safe dict in a single pass.

    `model_dump(mode="json")` renders Decimals as strings and dates as ISO
    strings, so the stored JSON round-trips Decimal-exact through
    `model_validate_json` on read. (The read path still goes through JSON:
    strict mode rejects those same strings in python-mode validation.)
    """
    return report.model_dump(mode="json")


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
    values: dict[str, object] = {
        "id": report.report_id,
        "company_id": report.company_id,
        "report_json": _report_to_json(report),
        "created_at": report.created_at,
    }
    # RM-08 columns exist after migration 0016; pre-0016 databases keep
    # working (provenance still frozen inside report_json).
    if "integrity_hash" in tables["reports"].c:
        values["integrity_hash"] = (
            report.provenance.integrity_hash or None if report.provenance else None
        )
    if "provenance_state" in tables["reports"].c:
        values["provenance_state"] = (
            report.provenance.provenance_state if report.provenance else "unknown"
        )
    db.execute(tables["reports"].insert().values(**values))
    db.commit()
    return report.report_id


def _row_to_report(row: RowMapping) -> CompanyReport:
    """Rebuild a CompanyReport from its stored row."""
    return _report_from_json(row["report_json"])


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
    row = (
        db.execute(sa.select(reports).where(reports.c.id == latest_snapshot_id)).mappings().first()
    )
    if row is None:
        return None
    return _row_to_report(row)


def get_report(db: Session, company_id: str, report_id: str) -> CompanyReport | None:
    """Return one persisted report by id for `company_id`, or None."""
    tables = _get_tables(db)
    reports = tables["reports"]
    row = (
        db.execute(
            sa.select(reports).where(reports.c.id == report_id, reports.c.company_id == company_id)
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    return _row_to_report(row)


def list_reports(db: Session, company_id: str, *, limit: int = 50) -> list[SavedReportSummary]:
    """Saved immutable report snapshots for a company, newest first."""
    tables = _get_tables(db)
    reports = tables["reports"]
    rows = db.execute(
        sa.select(reports)
        .where(reports.c.company_id == company_id)
        .order_by(reports.c.created_at.desc(), reports.c.id.desc())
        .limit(max(1, min(limit, 200)))
    ).mappings()
    summaries: list[SavedReportSummary] = []
    for row in rows:
        report = _row_to_report(row)
        summaries.append(
            SavedReportSummary(
                report_id=report.report_id,
                company_id=report.company_id,
                created_at=report.created_at,
                period_start=report.period_start,
                period_end=report.period_end,
                freshness_as_of=report.freshness_as_of,
            )
        )
    return summaries
