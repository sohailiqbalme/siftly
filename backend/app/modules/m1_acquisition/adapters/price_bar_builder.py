"""Build canonical PriceBars from adapter rows (shared by price adapters).

A price adapter knows the symbol it asked for, not our canonical
instrument/company ids. Bars therefore carry clearly-marked placeholder ids
(``unresolved:<symbol>`` / ``unresolved``); ingest_company rewrites only
instrument_id and company_id from the persisted instrument before storage,
so placeholders never reach the database. Currency, exchange, market,
adjustment basis, and retrieval time are the adapter-verified values and
are never relabelled by ingest.
"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import ValidationError

from app.contracts.canonical import PriceAdjustment, PriceBar
from app.modules.m1_acquisition.domain.errors import ProviderFetchError

PLACEHOLDER_COMPANY_ID = "unresolved"


def placeholder_instrument_id(symbol: str) -> str:
    """Placeholder instrument id an adapter stamps before ingest rewrites it."""
    return f"unresolved:{symbol.strip().upper()}"


def build_price_bar(
    provider: str,
    *,
    symbol: str,
    trade_date: date,
    currency: str,
    open_price: Decimal,
    high: Decimal,
    low: Decimal,
    close: Decimal,
    volume: int,
    adjustment: PriceAdjustment = "unadjusted",
    retrieved_at: datetime | None = None,
    exchange_mic: str | None = None,
    market_code: str | None = None,
) -> PriceBar:
    """Build one PriceBar with placeholder ids, or fail closed on bad values.

    A missing/invalid currency is an error, never a USD default. OHLC must
    be positive and internally consistent (high >= open/close >= low).
    """
    clean_currency = currency.strip().upper() if isinstance(currency, str) else ""
    if len(clean_currency) != 3 or not clean_currency.isalpha():
        raise ProviderFetchError(provider, "provider returned a missing or invalid currency")
    if min(open_price, high, low, close) <= 0:
        raise ProviderFetchError(provider, "invalid price bar values")
    if high < max(open_price, close) or low > min(open_price, close):
        raise ProviderFetchError(provider, "invalid price bar values")
    bar: PriceBar | None = None
    try:
        bar = PriceBar(
            instrument_id=placeholder_instrument_id(symbol),
            company_id=PLACEHOLDER_COMPANY_ID,
            trade_date=trade_date,
            currency=clean_currency,
            open=open_price,
            high=high,
            low=low,
            close=close,
            volume=volume,
            provider=provider,
            adjustment=adjustment,
            retrieved_at=retrieved_at,
            symbol=symbol.strip().upper(),
            exchange_mic=exchange_mic.strip().upper() if exchange_mic else None,
            market_code=market_code.strip().upper() if market_code else None,
        )
    except ValidationError:
        bar = None
    if bar is None:
        raise ProviderFetchError(provider, "invalid price bar values")
    return bar


def finalize_bars(bars: list[PriceBar], start_date: date, end_date: date) -> list[PriceBar]:
    """Filter to [start_date, end_date], dedupe by trade date, sort ascending.

    Duplicate trade dates with conflicting values fail closed instead of
    silently keeping the last row; identical duplicates collapse to one.
    """
    by_date: dict[date, PriceBar] = {}
    for bar in bars:
        if not (start_date <= bar.trade_date <= end_date):
            continue
        existing = by_date.get(bar.trade_date)
        if existing is not None and existing != bar:
            raise ProviderFetchError(bar.provider, "provider returned conflicting duplicate bars")
        by_date[bar.trade_date] = bar
    return [by_date[trade_date] for trade_date in sorted(by_date)]
