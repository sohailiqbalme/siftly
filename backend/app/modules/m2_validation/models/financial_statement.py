"""M2 FinancialStatement ORM model (FR-2, FR-3)."""

from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FinancialStatementRow(Base):
    """Normalized periodic filing statement (`financial_statements` table)."""

    __tablename__ = "financial_statements"
    __table_args__ = (
        # Lineage uniqueness (migration 0013): versions of one period
        # coexist; annual/quarterly and 8-K lineages never collide.
        UniqueConstraint(
            "company_id",
            "filing_family",
            "period_type",
            "period_end",
            "provider",
            "version",
            name="uq_statements_lineage_version",
        ),
        CheckConstraint("version >= 1", name="ck_statement_version_positive"),
        CheckConstraint(
            "period_start IS NULL OR period_start <= period_end",
            name="ck_statement_period_bounds",
        ),
        CheckConstraint("period_type IN ('annual', 'quarterly')", name="ck_statement_period_type"),
        CheckConstraint(
            "filing_type IN ('10-K', '10-K/A', '10-Q', '10-Q/A', '8-K', 'annual', 'quarterly')",
            name="ck_statement_filing_type",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filing_type: Mapped[str] = mapped_column(String(16), nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    period_type: Mapped[str] = mapped_column(String(16), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    filing_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    filed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    items: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    # Exact source concept per canonical item (migration 0007), e.g.
    # {"gross_profit": "us-gaap:GrossProfit"}. NULL on rows stored before
    # provenance was recorded: honestly unknown, never guessed.
    item_sources: Mapped[dict[str, str] | None] = mapped_column(JSON, nullable=True)
    # Per-item duration metadata (migration 0014, AUD-007): JSON map of
    # item -> {kind, period_start, period_end, duration_days, derived,
    # derivation}. NULL on legacy rows: duration honestly unknown.
    item_durations: Mapped[dict[str, dict[str, object]] | None] = mapped_column(JSON, nullable=True)
    # Restatement lineage + explicit date provenance (migration 0013).
    # NULL dates mean the source did not state them — never fabricated.
    filing_family: Mapped[str] = mapped_column(String(16), nullable=False, default="10-K")
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    acceptance_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    supersedes_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("financial_statements.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
