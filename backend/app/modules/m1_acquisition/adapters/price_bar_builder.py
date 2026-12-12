"""Build canonical PriceBars from adapter rows (shared by price adapters).

A price adapter knows the symbol it asked for, not our canonical
instrument/company ids. Bars therefore carry clearly-marked placeholder ids
(``unresolved:<symbol>`` / ``unresolved``); ingest_company rewrites
instrument_id, company_id, and currency from the persisted instrument before
storage, so placeholders never reach the database.
"""

from datetime import date
from decimal import Decimal

from pydantic import ValidationError

from app.contracts.canonical import PriceBar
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
) -> PriceBar:
    """Build one PriceBar with placeholder ids, or fail closed on bad values."""
    clean_currency = currency.strip().upper()
    if len(clean_currency) != 3 or not clean_currency.isalpha():
        clean_currency = "USD"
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
        )
    except ValidationError:
        bar = None
    if bar is None:
        raise ProviderFetchError(provider, "invalid price bar values")
    return bar


def finalize_bars(bars: list[PriceBar], start_date: date, end_date: date) -> list[PriceBar]:
    """Filter to [start_date, end_date], dedupe by trade date, sort ascending."""
    by_date: dict[date, PriceBar] = {}
    for bar in bars:
        if start_date <= bar.trade_date <= end_date:
            by_date[bar.trade_date] = bar
    return [by_date[trade_date] for trade_date in sorted(by_date)]
