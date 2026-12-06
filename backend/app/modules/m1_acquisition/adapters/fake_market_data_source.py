"""Fake/test MarketDataSource implementation (FR-2, ADR-0007).

The primary licensed price provider is TBD. This adapter returns only explicitly
provided synthetic test bars so tests and local workflows work without touching an
unapproved provider or Yahoo Finance.
"""

from collections.abc import Mapping
from datetime import date

from app.contracts.canonical import PriceBar


class FakeMarketDataSource:
    """Test/local implementation of the MarketDataSource Protocol."""

    def __init__(
        self,
        bars_by_symbol: Mapping[str, list[PriceBar]] | None = None,
        *,
        healthy: bool = True,
    ) -> None:
        self._bars_by_symbol = {
            symbol.upper(): list(bars) for symbol, bars in (bars_by_symbol or {}).items()
        }
        self._healthy = healthy

    @property
    def provider_name(self) -> str:
        """Explicit fake provider identifier — never disguised as a real vendor."""
        return "FAKE_TEST_PROVIDER"

    @property
    def licence_tier_note(self) -> str:
        """Documents TBD status and Yahoo Finance rejection."""
        return (
            "Fake test-only price adapter; real licensed price provider is TBD (ADR-0007). "
            "Yahoo Finance is rejected."
        )

    def fetch_daily_prices(
        self,
        symbol: str,
        market_code: str,
        start_date: date,
        end_date: date,
    ) -> list[PriceBar]:
        """Return synthetic PriceBars in [start_date, end_date]; never hits the internet."""
        del market_code
        bars = self._bars_by_symbol.get(symbol.upper(), [])
        return [bar for bar in bars if start_date <= bar.trade_date <= end_date]

    def health_check(self) -> bool:
        """Return configured fake health state."""
        return self._healthy
