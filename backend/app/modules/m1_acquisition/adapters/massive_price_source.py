"""Massive (formerly Polygon.io) Stocks Basic price adapter (free tier).

Implements the MarketDataSource port. Free Stocks Basic limits (research
brief 2026-12-11): 5 calls/minute, end-of-day US stocks, 2 years of history,
personal non-professional use — pacing, quota, and history/page limits come
from config/providers.yaml and the requested range is clamped to the free
history window. The API key is sent as an Authorization Bearer header,
never in the URL. Failures raise ProviderFetchError; ingest fails closed.

Identity: Massive Stocks Basic covers US listings priced in USD only, and
its aggregates carry no currency/exchange fields, so the adapter cannot
verify the exchange from the provider response. It therefore fails
closed before any call unless the requested market is US, the expected
currency is USD, and the caller supplies an explicit expected exchange
MIC (resolved from the request, filing-directory data, or a stored
instrument — never a default) that is a known US MIC (config); the
returned ticker must match the requested symbol exactly. The stamped
MIC is that caller-resolved listing identity, not a provider claim.
Prices are requested explicitly unadjusted (``adjusted=false``) and that
basis is stored on every bar.
"""

import time
from collections.abc import Callable, Collection
from datetime import UTC, date, datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx

from app.contracts.canonical import PriceBar
from app.core.security_guards import validate_outbound_url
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
from app.modules.m1_acquisition.adapters.provider_http import (
    DEFAULT_MAX_RESPONSE_BYTES,
    ProviderHttpClient,
)
from app.modules.m1_acquisition.domain.errors import ProviderFetchError

PROVIDER_NAME = "massive"
_ALLOWED_HOSTS = frozenset({"api.massive.com"})  # SSRF pin (P10-009)
_MARKET_TIMEZONE = ZoneInfo("America/New_York")
_DEFAULT_SUPPORTED_MICS = ("XNAS", "XNYS", "ARCX", "XASE", "XCBO", "IEXG", "XNMS", "XNGS", "XNCM")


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
        max_history_days: int = 729,
        page_limit: int = 50000,
        max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
        daily_call_quota: int | None = None,
        supported_exchange_mics: Collection[str] = _DEFAULT_SUPPORTED_MICS,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
        now_fn: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._api_key = api_key
        self._base_url = validate_outbound_url(base_url, allowed_hosts=_ALLOWED_HOSTS).rstrip("/")
        self._max_history_days = max(1, max_history_days)
        self._page_limit = max(1, page_limit)
        self._supported_mics = {mic.strip().upper() for mic in supported_exchange_mics}
        self._now = now_fn
        self._http = ProviderHttpClient(
            PROVIDER_NAME,
            allowed_hosts=_ALLOWED_HOSTS,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            min_interval_seconds=min_interval_seconds,
            max_response_bytes=max_response_bytes,
            daily_call_quota=daily_call_quota,
            http_client=http_client,
            sleep_fn=sleep_fn,
            clock_fn=clock_fn,
            now_fn=now_fn,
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
        *,
        expected_currency: str,
        expected_exchange_mic: str | None = None,
    ) -> list[PriceBar]:
        """Fetch unadjusted daily bars, verifying the returned listing identity."""
        if not self._api_key:
            raise ProviderFetchError(PROVIDER_NAME, "price provider key is not configured")
        # Coverage identity gate: US listings in USD on a known US exchange.
        if market_code.strip().upper() != "US" or expected_currency.strip().upper() != "USD":
            raise ProviderFetchError(
                PROVIDER_NAME,
                "provider covers US listings in USD only; requested identity does not match",
            )
        # No MIC, no bars: aggregates carry no exchange field, so
        # stamping an unstated MIC would be inventing the venue.
        if expected_exchange_mic is None or not expected_exchange_mic.strip():
            raise ProviderFetchError(
                PROVIDER_NAME,
                "an explicit listing exchange MIC is required; none was stated",
            )
        listing_mic = expected_exchange_mic.strip().upper()
        if listing_mic not in self._supported_mics:
            raise ProviderFetchError(
                PROVIDER_NAME,
                "provider does not cover the requested exchange",
            )
        if end_date < start_date:
            return []
        clamped_start = max(start_date, end_date - timedelta(days=self._max_history_days))
        ticker = quote(symbol.strip().upper(), safe="")
        url = (
            f"{self._base_url}/v2/aggs/ticker/{ticker}/range/1/day/"
            f"{clamped_start.isoformat()}/{end_date.isoformat()}"
        )
        response = self._http.get(
            url,
            params={"adjusted": "false", "sort": "asc", "limit": str(self._page_limit)},
            headers={"Authorization": f"Bearer {self._api_key}"},
        )
        retrieved_at = self._now()
        payload = parse_json_object(PROVIDER_NAME, response)
        status = payload.get("status")
        if isinstance(status, str) and status.upper() == "ERROR":
            raise ProviderFetchError(PROVIDER_NAME, "provider returned an error")
        require_ok_status(PROVIDER_NAME, response)
        reported_ticker = payload.get("ticker")
        if not isinstance(reported_ticker, str) or (
            reported_ticker.strip().upper() != symbol.strip().upper()
        ):
            raise ProviderFetchError(
                PROVIDER_NAME, "provider returned a different symbol than requested"
            )

        results = as_list(payload.get("results"))
        if not results:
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
                    adjustment="unadjusted",
                    retrieved_at=retrieved_at,
                    exchange_mic=listing_mic,
                    market_code="US",
                )
            )
        return finalize_bars(bars, start_date, end_date)

    @staticmethod
    def _trade_date(epoch_ms: object) -> date:
        """Convert a Massive epoch-millisecond bar start to its market date.

        Daily aggregates start at midnight US/Eastern; converting in the
        market timezone (not UTC) keeps the trade date correct across DST.
        """
        if isinstance(epoch_ms, bool) or not isinstance(epoch_ms, int):
            raise ProviderFetchError(PROVIDER_NAME, "missing or invalid timestamp value")
        trade_date: date | None = None
        try:
            trade_date = datetime.fromtimestamp(epoch_ms / 1000, tz=_MARKET_TIMEZONE).date()
        except (OverflowError, OSError, ValueError):
            trade_date = None
        if trade_date is None:
            raise ProviderFetchError(PROVIDER_NAME, "missing or invalid timestamp value")
        return trade_date
