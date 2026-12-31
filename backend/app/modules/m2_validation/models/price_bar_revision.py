"""M2 PriceBarRevision ORM model: append-only prior-value retention (AUD-024).

`price_bars` holds the current bar per identity; every version of that
bar (first store and each provider correction, including a late-arriving
older retrieval) is retained here as its own immutable row so prior
values are never destroyed by an in-place correction and an as-of read
can reproduce what was known at a past retrieval time. Migration 0018.
"""

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class PriceBarRevisionRow(Base):
    """One retained version of a price bar (`price_bar_revisions` table)."""

    __tablename__ = "price_bar_revisions"
    __table_args__ = (
        UniqueConstraint("price_bar_id", "version", name="uq_price_bar_revisions_version"),
        CheckConstraint(
            "open >= 0 AND high >= 0 AND low >= 0 AND close >= 0", name="ck_pbr_ohlc_pos"
        ),
        CheckConstraint("high >= low", name="ck_pbr_high_ge_low"),
        CheckConstraint("volume >= 0", name="ck_pbr_volume_non_negative"),
        CheckConstraint(
            "high >= open AND high >= close AND low <= open AND low <= close",
            name="ck_pbr_ohlc_envelope",
        ),
        CheckConstraint(
            "adjustment IS NULL OR adjustment IN ('unadjusted', 'split_adjusted', "
            "'dividend_adjusted', 'split_and_dividend_adjusted')",
            name="ck_pbr_adjustment_basis",
        ),
        CheckConstraint("version >= 1", name="ck_pbr_version_positive"),
        Index(
            "ix_price_bar_revisions_identity_asof",
            "instrument_id",
            "trade_date",
            "provider",
            "retrieved_at",
        ),
    )

    # Deterministic: f"{price_bar_id}:v{version}" (price_bar ids already
    # embed instrument/date/provider/basis and can exceed 36 chars).
    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    price_bar_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("price_bars.id", ondelete="CASCADE"), nullable=False, index=True
    )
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
    adjustment: Mapped[str | None] = mapped_column(String(32), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    # Effective time: when this version was retrieved from the provider.
    # NULL only for a backfilled pre-0018 row whose retrieval time was
    # never recorded — honestly unknown, never defaulted.
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # When this revision row itself was recorded (differs from
    # retrieved_at for a late-arriving older retrieval).
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
