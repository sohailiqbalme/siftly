"""M2 Market and Exchange ORM models (FR-3)."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class MarketRow(Base):
    """Market entity (`markets` table) — universal, provider-independent."""

    __tablename__ = "markets"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    exchanges: Mapped[list["ExchangeRow"]] = relationship(back_populates="market", lazy="raise")


class ExchangeRow(Base):
    """Stock exchange entity (`exchanges` table) belonging to one Market."""

    __tablename__ = "exchanges"

    mic: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    market_code: Mapped[str] = mapped_column(
        String(16), ForeignKey("markets.code", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    market: Mapped[MarketRow] = relationship(back_populates="exchanges", lazy="raise")
