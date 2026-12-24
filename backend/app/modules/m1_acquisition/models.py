"""M1 acquisition SQLAlchemy ORM models (module-owned tables).

OBS-001 filing-event evidence (night run T5): one immutable check row
per ingestion feed read, with its dated event rows. A later check
inserts new rows; history is never edited in place.
"""

from datetime import UTC, date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FilingEventImmutabilityError(ValueError):
    """Raised if code attempts an in-place UPDATE on filing-event evidence."""


def _block_update(mapper: Mapper[object], connection: Connection, target: object) -> None:
    """SQLAlchemy before_update listener: evidence rows are append-only."""
    del mapper, connection
    raise FilingEventImmutabilityError(
        f"{type(target).__name__} is immutable and cannot be changed in place; "
        "insert a new check instead."
    )


class FilingEventCheckRow(Base):
    """One OBS-001 feed check for a company (`filing_event_checks` table)."""

    __tablename__ = "filing_event_checks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('events_found', 'none_found', 'not_available')",
            name="ck_filing_event_check_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    observation_id: Mapped[str] = mapped_column(String(32), nullable=False)
    observation_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    checked_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    checked_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )


class FilingEventRow(Base):
    """One dated OBS-001 filing event (`filing_events` table)."""

    __tablename__ = "filing_events"
    __table_args__ = (
        UniqueConstraint(
            "check_id", "accession_number", "kind", name="uq_filing_events_check_event"
        ),
        CheckConstraint(
            "(kind = 'late_filing_notice' AND item IS NULL) OR "
            "(kind = 'auditor_change' AND item = '4.01') OR "
            "(kind = 'non_reliance_restatement' AND item = '4.02')",
            name="ck_filing_event_kind_item",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    check_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("filing_event_checks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(48), nullable=False)
    form: Mapped[str] = mapped_column(String(32), nullable=False)
    item: Mapped[str | None] = mapped_column(String(16), nullable=True)
    filing_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    report_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    accession_number: Mapped[str] = mapped_column(String(32), nullable=False)
    filing_url: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )


event.listen(FilingEventCheckRow, "before_update", _block_update)
event.listen(FilingEventRow, "before_update", _block_update)
event.listen(FilingEventCheckRow, "before_delete", _block_update)
event.listen(FilingEventRow, "before_delete", _block_update)

__all__ = ["FilingEventCheckRow", "FilingEventImmutabilityError", "FilingEventRow"]
