"""M2 PeerComparison ORM model (FR-7, FR-8). Stores median/range only, never ranking."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class PeerComparisonRow(Base):
    """Peer comparison record (`peer_comparisons` table) — median and range only."""

    __tablename__ = "peer_comparisons"
    __table_args__ = (
        UniqueConstraint(
            "snapshot_id",
            "target_company_id",
            "metric_id",
            name="uq_peer_snapshot_target_metric",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("analysis_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_company_id: Mapped[str] = mapped_column(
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
    target_position: Mapped[str] = mapped_column(String(32), nullable=False)
    peer_median: Mapped[Decimal | None] = mapped_column(Numeric(38, 12), nullable=True)
    peer_min: Mapped[Decimal | None] = mapped_column(Numeric(38, 12), nullable=True)
    peer_max: Mapped[Decimal | None] = mapped_column(Numeric(38, 12), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    fiscal_year_mismatch_flagged: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    peer_company_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    peer_values: Mapped[list[dict[str, str | None]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
