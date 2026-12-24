"""M2 PriceBar ORM model (FR-2, FR-3). Monetary OHLC stored as NUMERIC(28, 8) (0013)."""

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class PriceBarRow(Base):
    """Normalized daily price bar (`price_bars` table) from an approved price adapter."""

    __tablename__ = "price_bars"
    __table_args__ = (
        UniqueConstraint(
            "instrument_id",
            "trade_date",
            "provider",
            "adjustment",
            name="uq_price_bars_identity",
        ),
        CheckConstraint("open >= 0 AND high >= 0 AND low >= 0 AND close >= 0", name="ck_ohlc_pos"),
        CheckConstraint("high >= low", name="ck_high_ge_low"),
        CheckConstraint("volume >= 0", name="ck_volume_non_negative"),
        CheckConstraint(
            "high >= open AND high >= close AND low <= open AND low <= close",
            name="ck_price_ohlc_envelope",
        ),
        CheckConstraint(
            "adjustment IS NULL OR adjustment IN ('unadjusted', 'split_adjusted', "
            "'dividend_adjusted', 'split_and_dividend_adjusted')",
            name="ck_price_adjustment_basis",
        ),
        CheckConstraint("version >= 1", name="ck_price_version_positive"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    open: Mapped[Decimal] = mapped_column(Numeric(28, 8), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(28, 8), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(28, 8), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(28, 8), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    # Provenance (migration 0006): adjustment basis the provider was
    # asked for and when the bar was last retrieved. NULL on rows stored
    # before they were recorded — honestly unknown, never defaulted.
    # `version` counts provider corrections applied in place by M1.
    adjustment: Mapped[str | None] = mapped_column(String(32), nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
