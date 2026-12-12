"""Fail-closed price adapter used when no provider/key is configured.

Implements the MarketDataSource port honestly: health_check is False, no
bars are ever returned, and provider_name says why (``none-configured`` or
``<provider>-unconfigured``). Ingest flags PRICE_PROVIDER_UNAVAILABLE and
price metrics stay "Not available" — never sample data.
"""

from datetime import date

from app.contracts.canonical import PriceBar


class UnavailablePriceSource:
    """MarketDataSource that is configured off or missing its API key."""

    def __init__(self, provider_name: str = "none-configured", reason: str = "") -> None:
        self._provider_name = provider_name
        self._reason = reason or "No price provider is configured."

    @property
    def provider_name(self) -> str:
        """Honest identifier, e.g. none-configured or twelve_data-unconfigured."""
        return self._provider_name

    @property
    def licence_tier_note(self) -> str:
        """Why prices are unavailable and what would enable them."""
        return (
            f"{self._reason} Price metrics stay Not available until a free "
            "provider key is configured; raw prices are never redistributed."
        )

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
        """Return no bars — fail closed, never invent prices."""
        del symbol, market_code, start_date, end_date, expected_currency, expected_exchange_mic
        return []

    def close(self) -> None:
        """No client to close; present for adapter lifecycle symmetry."""

    def health_check(self) -> bool:
        """Always unhealthy: no provider is usable."""
        return False
