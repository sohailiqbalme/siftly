"""M6 evidence SQLAlchemy ORM models (module-owned tables)."""

from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, event
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ReportImmutabilityError(ValueError):
    """Raised if code attempts an in-place UPDATE on an immutable report row."""


def _block_report_update(mapper: Mapper[object], connection: Connection, target: object) -> None:
    """SQLAlchemy before_update listener preventing in-place report edits (FR-9).

    Module-local: the api.py-only boundary forbids importing the M2 guard.
    """
    del mapper, connection
    raise ReportImmutabilityError(
        f"{type(target).__name__} is immutable and cannot be changed in place; "
        "insert a new versioned record instead."
    )


class ReportRow(Base):
    """Persisted structured company analysis report, one row per run (FR-9, FR-10).

    The id is the report id and also the snapshot id of the
    `analysis_snapshots` row written for the same run. The assembled report
    is stored as JSON; Decimals inside it are stored as strings and the
    report is rebuilt with `CompanyReport.model_validate_json`.
    """

    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )
    # RM-08: frozen-provenance integrity, mirrored from report_json for
    # cheap verification. NULL hash + "unknown" is the explicit legacy
    # backfill (migration 0016) — never invented from live rows.
    integrity_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provenance_state: Mapped[str] = mapped_column(
        String(16), nullable=False, default="unknown", server_default="unknown"
    )


event.listen(ReportRow, "before_update", _block_report_update)
event.listen(ReportRow, "before_delete", _block_report_update)

__all__ = ["ReportImmutabilityError", "ReportRow"]
