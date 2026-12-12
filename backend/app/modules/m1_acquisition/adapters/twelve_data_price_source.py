"""Twelve Data Basic price adapter (free tier, end-of-day daily bars).

Implements the MarketDataSource port. Free Basic limits (research brief
2026-12-11): 8 credits/minute, 800/day, personal/internal non-display use —
pacing comes from config/providers.yaml. The API key is sent as the
``apikey`` query parameter because that is Twelve Data's documented design;
ProviderHttpClient guarantees the URL (and key) never appears in errors or
logs. Failures raise ProviderFetchError; ingest fails closed on it.
"""

import time
from collections.abc import Callable
from datetime import date

import httpx

from app.contracts.canonical import PriceBar
from app.modules.m1_acquisition.adapters.payload_parsing import (
    as_dict,
    as_list,
    parse_decimal,
    parse_iso_date,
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

PROVIDER_NAME = "twelve_data"
_MAX_OUTPUT_SIZE = 5000


class TwelveDataPriceSource:
    """Twelve Data /time_series daily bars behind the MarketDataSource port."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.twelvedata.com",
        timeout_seconds: float = 10.0,
        max_retries: int = 1,
        min_interval_seconds: float = 8.0,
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
        """Free Basic licence constraint (personal/internal educational use)."""
        return (
            "Twelve Data Basic free tier: personal/internal educational use only, "
            "non-display; no redistribution of raw prices. Calculated metrics are "
            "shown with source and price-as-of date."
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
        del market_code  # Twelve Data resolves the listing by symbol.
        if not self._api_key:
            raise ProviderFetchError(PROVIDER_NAME, "TWELVE_DATA_API_KEY is not configured")
        if end_date < start_date:
            return []
        output_size = min(_MAX_OUTPUT_SIZE, (end_date - start_date).days + 1)
        response = self._http.get(
            f"{self._base_url}/time_series",
            params={
                "symbol": symbol.strip().upper(),
                "interval": "1day",
                "outputsize": str(output_size),
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "order": "ASC",
                "apikey": self._api_key,
            },
        )
        payload = parse_json_object(PROVIDER_NAME, response)
        if payload.get("status") == "error":
            # Provider error payload (also used for HTTP 200 responses).
            # Only the numeric code is surfaced — never the message or URL.
            code = payload.get("code")
            detail = f" (code {code})" if isinstance(code, int) else ""
            raise ProviderFetchError(PROVIDER_NAME, f"provider returned an error{detail}")
        require_ok_status(PROVIDER_NAME, response)

        meta = as_dict(payload.get("meta")) or {}
        currency = meta.get("currency")
        values = as_list(payload.get("values"))
        if values is None:
            return []
        bars: list[PriceBar] = []
        for raw in values:
            row = as_dict(raw)
            if row is None:
                raise ProviderFetchError(PROVIDER_NAME, "malformed price row")
            bars.append(
                build_price_bar(
                    PROVIDER_NAME,
                    symbol=symbol,
                    trade_date=parse_iso_date(PROVIDER_NAME, row.get("datetime"), "datetime"),
                    currency=currency if isinstance(currency, str) else "USD",
                    open_price=parse_decimal(PROVIDER_NAME, row.get("open"), "open"),
                    high=parse_decimal(PROVIDER_NAME, row.get("high"), "high"),
                    low=parse_decimal(PROVIDER_NAME, row.get("low"), "low"),
                    close=parse_decimal(PROVIDER_NAME, row.get("close"), "close"),
                    volume=parse_volume(PROVIDER_NAME, row.get("volume")),
                )
            )
        return finalize_bars(bars, start_date, end_date)
