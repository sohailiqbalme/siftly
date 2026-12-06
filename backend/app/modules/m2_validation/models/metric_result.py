"""M2 MetricResult ORM model (FR-4, FR-9). Immutable once saved; ratio stored as NUMERIC(20, 6)."""

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class MetricResultRow(Base):
    """Calculated metric or fail-closed unavailability (`metric_results` table)."""

    __tablename__ = "metric_results"
    __table_args__ = (
        UniqueConstraint(
            "snapshot_id",
            "metric_id",
            "period_end",
            "version",
            name="uq_metric_results_snapshot_metric_period_version",
        ),
        CheckConstraint(
            "(status = 'computed' AND value IS NOT NULL) OR "
            "(status IN ('not_applicable', 'insufficient_data') AND value IS NULL)",
            name="ck_metric_status_value_consistency",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("analysis_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("evidence_records.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    metric_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
