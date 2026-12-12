"""Fake/test MarketDataSource implementation (FR-2, ADR-0007).

Real price adapters are the free Twelve Data / Massive adapters
(D93–D94); a primary licensed provider is still TBD (B2). This adapter
returns only explicitly provided synthetic test bars so tests and local
workflows work without touching any real or unapproved provider.
"""

from collections.abc import Mapping
from datetime import date

from app.contracts.canonical import PriceBar
from app.modules.m1_acquisition.domain.errors import ProviderFetchError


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
        """Test-only licence note; never a real vendor."""
        return "Fake test-only price adapter; never wired into production selection."

    def fetch_daily_prices(
        self,
        symbol: str,
        market_code: str,
        start_date: date,
        end_date: date,
        *,
        expected_currency: str,
        expected_exchange_mic: str | None = None,
    ) -> list[PriceBar]:
        """Return synthetic PriceBars in [start_date, end_date]; never hits the internet.

        Identity is verified like a real adapter: a bar whose currency,
        exchange, or market does not match the request fails closed.
        """
        bars = [
            bar
            for bar in self._bars_by_symbol.get(symbol.upper(), [])
            if start_date <= bar.trade_date <= end_date
        ]
        for bar in bars:
            if bar.currency != expected_currency.strip().upper():
                raise ProviderFetchError(
                    self.provider_name, "fake bar currency does not match the request"
                )
            if (
                expected_exchange_mic is not None
                and bar.exchange_mic is not None
                and bar.exchange_mic != expected_exchange_mic.strip().upper()
            ):
                raise ProviderFetchError(
                    self.provider_name, "fake bar exchange does not match the request"
                )
            if bar.market_code is not None and bar.market_code != market_code.strip().upper():
                raise ProviderFetchError(
                    self.provider_name, "fake bar market does not match the request"
                )
        return bars

    def close(self) -> None:
        """No client to close; present for adapter lifecycle symmetry."""

    def health_check(self) -> bool:
        """Return configured fake health state."""
        return self._healthy
