"""M2 FinancialStatement ORM model (FR-2, FR-3)."""

from datetime import UTC, date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class FinancialStatementRow(Base):
    """Normalized periodic filing statement (`financial_statements` table)."""

    __tablename__ = "financial_statements"
    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "filing_type",
            "period_end",
            "provider",
            name="uq_statements_company_filing_period_provider",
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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
