"""Massive (formerly Polygon.io) Stocks Basic price adapter (free tier).

Implements the MarketDataSource port. Free Stocks Basic limits (research
brief 2026-12-11): 5 calls/minute, end-of-day US stocks, 2 years of history,
personal non-professional use — pacing comes from config/providers.yaml and
the requested range is clamped to the free history window. The API key is
sent as an Authorization Bearer header, never in the URL. Failures raise
ProviderFetchError; ingest fails closed on it.
"""

import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from urllib.parse import quote

import httpx

from app.contracts.canonical import PriceBar
from app.modules.m1_acquisition.adapters.payload_parsing import (
    as_dict,
    as_list,
    parse_decimal,
    parse_json_object,
    parse_volume,
    require_ok_status,
)
from app.modules.m1_acquisition.adapters.price_bar_builder import (
    build_price_bar,
    finalize_bars,
)
from app.modules.m1_acquisition.adapters.provider_http import ProviderHttpClient
from app.modules.m1_acquisition.domain.errors import ProviderFetchError

PROVIDER_NAME = "massive"
# Free tier history is 2 years; stay a day inside it so the oldest bar is
# never rejected for being just outside the window.
_MAX_HISTORY_DAYS = 729


class MassivePriceSource:
    """Massive /v2/aggs daily bars behind the MarketDataSource port."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.massive.com",
        timeout_seconds: float = 10.0,
        max_retries: int = 1,
        min_interval_seconds: float = 13.0,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._http = ProviderHttpClient(
            PROVIDER_NAME,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            min_interval_seconds=min_interval_seconds,
            http_client=http_client,
            sleep_fn=sleep_fn,
            clock_fn=clock_fn,
        )

    @property
    def provider_name(self) -> str:
        """Stable provider identifier stored on every bar."""
        return PROVIDER_NAME

    @property
    def licence_tier_note(self) -> str:
        """Free Stocks Basic licence constraint (personal/internal use)."""
        return (
            "Massive Stocks Basic free tier: personal, non-professional internal "
            "educational use only; no redistribution or customer-facing display "
            "of raw prices. Calculated metrics are shown with source and "
            "price-as-of date."
        )

    def health_check(self) -> bool:
        """Healthy when a key is configured (no quota-burning network ping)."""
        return bool(self._api_key)

    def close(self) -> None:
        """Close the underlying HTTP client if owned."""
        self._http.close()

    def fetch_daily_prices(
        self,
        symbol: str,
        market_code: str,
        start_date: date,
        end_date: date,
    ) -> list[PriceBar]:
        """Fetch unadjusted daily bars for symbol in [start_date, end_date]."""
        del market_code  # Massive Stocks Basic covers US listings by ticker.
        if not self._api_key:
            raise ProviderFetchError(PROVIDER_NAME, "MASSIVE_API_KEY is not configured")
        if end_date < start_date:
            return []
        clamped_start = max(start_date, end_date - timedelta(days=_MAX_HISTORY_DAYS))
        ticker = quote(symbol.strip().upper(), safe="")
        url = (
            f"{self._base_url}/v2/aggs/ticker/{ticker}/range/1/day/"
            f"{clamped_start.isoformat()}/{end_date.isoformat()}"
        )
        response = self._http.get(
            url,
            params={"adjusted": "false", "sort": "asc", "limit": "50000"},
            headers={"Authorization": f"Bearer {self._api_key}"},
        )
        payload = parse_json_object(PROVIDER_NAME, response)
        status = payload.get("status")
        if isinstance(status, str) and status.upper() == "ERROR":
            raise ProviderFetchError(PROVIDER_NAME, "provider returned an error")
        require_ok_status(PROVIDER_NAME, response)

        results = as_list(payload.get("results"))
        if results is None:
            return []
        bars: list[PriceBar] = []
        for raw in results:
            row = as_dict(raw)
            if row is None:
                raise ProviderFetchError(PROVIDER_NAME, "malformed price row")
            bars.append(
                build_price_bar(
                    PROVIDER_NAME,
                    symbol=symbol,
                    trade_date=self._trade_date(row.get("t")),
                    currency="USD",
                    open_price=parse_decimal(PROVIDER_NAME, row.get("o"), "open"),
                    high=parse_decimal(PROVIDER_NAME, row.get("h"), "high"),
                    low=parse_decimal(PROVIDER_NAME, row.get("l"), "low"),
                    close=parse_decimal(PROVIDER_NAME, row.get("c"), "close"),
                    volume=parse_volume(PROVIDER_NAME, row.get("v")),
                )
            )
        return finalize_bars(bars, start_date, end_date)

    @staticmethod
    def _trade_date(epoch_ms: object) -> date:
        """Convert a Massive epoch-millisecond bar start to its UTC date.

        Daily aggregates start at midnight US/Eastern, which is 04:00/05:00
        UTC on the same calendar date, so the UTC date is the trade date.
        """
        if isinstance(epoch_ms, bool) or not isinstance(epoch_ms, int):
            raise ProviderFetchError(PROVIDER_NAME, "missing or invalid timestamp value")
        trade_date: date | None = None
        try:
            trade_date = datetime.fromtimestamp(epoch_ms / 1000, tz=UTC).date()
        except (OverflowError, OSError, ValueError):
            trade_date = None
        if trade_date is None:
            raise ProviderFetchError(PROVIDER_NAME, "missing or invalid timestamp value")
        return trade_date
