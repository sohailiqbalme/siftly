"""M2 RiskFinding ORM model (FR-5, FR-6)."""

from datetime import UTC, date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class RiskFindingRow(Base):
    """Structured deterministic risk or divergence finding (`risk_findings` table)."""

    __tablename__ = "risk_findings"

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
    rule_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    label: Mapped[str] = mapped_column(String(32), nullable=False)
    triggered: Mapped[bool] = mapped_column(Boolean, nullable=False)
    threshold_version: Mapped[str] = mapped_column(String(64), nullable=False)
    affected_periods: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    # T10A distance entries as JSON (migration 0009); NULL on rows stored
    # before the field existed — never back-filled with a guessed distance.
    threshold_distances: Mapped[list[dict[str, object]] | None] = mapped_column(
        JSON, nullable=True, default=None
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
