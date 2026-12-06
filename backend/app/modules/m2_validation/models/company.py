"""M2 Company and Instrument ORM models (FR-3)."""

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class CompanyRow(Base):
    """Canonical listed company (`companies` table), market- and sector-independent."""

    __tablename__ = "companies"
    __table_args__ = (
        CheckConstraint(
            "fiscal_year_end_month >= 1 AND fiscal_year_end_month <= 12",
            name="ck_companies_fiscal_month",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    sector: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    market_code: Mapped[str] = mapped_column(
        String(16), ForeignKey("markets.code", ondelete="RESTRICT"), nullable=False, index=True
    )
    fiscal_year_end_month: Mapped[int] = mapped_column(Integer, nullable=False)
    external_ids: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    instruments: Mapped[list["InstrumentRow"]] = relationship(
        back_populates="company", lazy="raise"
    )


class InstrumentRow(Base):
    """Tradable equity instrument (`instruments` table) for a canonical company."""

    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("ticker", "exchange_mic", name="uq_instruments_ticker_exchange"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ticker: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    exchange_mic: Mapped[str] = mapped_column(
        String(16), ForeignKey("exchanges.mic", ondelete="RESTRICT"), nullable=False, index=True
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    company: Mapped[CompanyRow] = relationship(back_populates="instruments", lazy="raise")
