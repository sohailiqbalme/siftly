"""Twelve Data Basic price adapter (free tier, end-of-day daily bars).

Implements the MarketDataSource port. Free Basic limits (research brief
2026-12-11): 8 credits/minute, 800/day, personal/internal non-display use —
pacing, quota, and size limits come from config/providers.yaml. The API key
is sent as the ``apikey`` query parameter because that is Twelve Data's
documented design; ProviderHttpClient guarantees the URL (and key) never
appears in errors or logs. Failures raise ProviderFetchError; ingest fails
closed on it.

Identity: the response ``meta`` symbol/currency/exchange must match the
requested listing identity or the whole fetch fails closed. Prices are
requested explicitly unadjusted (documented ``adjust=none``; the provider
default is split-adjusted) and that basis is stored on every bar.
"""

import time
from collections.abc import Callable
from datetime import UTC, date, datetime

import httpx

from app.contracts.canonical import PriceBar
from app.core.security_guards import validate_outbound_url
from app.modules.m1_acquisition.adapters.exchange_identity import verify_listing_identity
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
from app.modules.m1_acquisition.adapters.provider_http import (
    DEFAULT_MAX_RESPONSE_BYTES,
    ProviderHttpClient,
)
from app.modules.m1_acquisition.domain.errors import ProviderFetchError

PROVIDER_NAME = "twelve_data"
_ALLOWED_HOSTS = frozenset({"api.twelvedata.com"})  # SSRF pin (P10-009)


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
        max_output_size: int = 5000,
        max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
        daily_call_quota: int | None = None,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
        now_fn: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._api_key = api_key
        self._base_url = validate_outbound_url(base_url, allowed_hosts=_ALLOWED_HOSTS).rstrip("/")
        self._max_output_size = max(1, max_output_size)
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
        *,
        expected_currency: str,
        expected_exchange_mic: str | None = None,
    ) -> list[PriceBar]:
        """Fetch unadjusted daily bars, verifying the returned listing identity."""
        if not self._api_key:
            raise ProviderFetchError(PROVIDER_NAME, "price provider key is not configured")
        if end_date < start_date:
            return []
        output_size = min(self._max_output_size, (end_date - start_date).days + 1)
        response = self._http.get(
            f"{self._base_url}/time_series",
            params={
                "symbol": symbol.strip().upper(),
                "interval": "1day",
                "outputsize": str(output_size),
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "order": "ASC",
                # Documented unadjusted mode; provider default is "splits".
                "adjust": "none",
                "apikey": self._api_key,
            },
        )
        retrieved_at = self._now()
        payload = parse_json_object(PROVIDER_NAME, response)
        if payload.get("status") == "error":
            # Provider error payload (also used for HTTP 200 responses).
            # Only the numeric code is surfaced — never the message or URL.
            code = payload.get("code")
            detail = f" (code {code})" if isinstance(code, int) else ""
            raise ProviderFetchError(PROVIDER_NAME, f"provider returned an error{detail}")
        require_ok_status(PROVIDER_NAME, response)

        values = as_list(payload.get("values"))
        if not values:
            return []
        meta = as_dict(payload.get("meta")) or {}
        verified_mic = verify_listing_identity(
            PROVIDER_NAME,
            expected_symbol=symbol,
            reported_symbol=meta.get("symbol"),
            expected_currency=expected_currency,
            reported_currency=meta.get("currency"),
            expected_exchange_mic=expected_exchange_mic,
            reported_exchange=meta.get("exchange"),
            reported_mic=meta.get("mic_code"),
        )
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
                    currency=expected_currency,
                    open_price=parse_decimal(PROVIDER_NAME, row.get("open"), "open"),
                    high=parse_decimal(PROVIDER_NAME, row.get("high"), "high"),
                    low=parse_decimal(PROVIDER_NAME, row.get("low"), "low"),
                    close=parse_decimal(PROVIDER_NAME, row.get("close"), "close"),
                    volume=parse_volume(PROVIDER_NAME, row.get("volume")),
                    adjustment="unadjusted",
                    retrieved_at=retrieved_at,
                    exchange_mic=verified_mic,
                    market_code=market_code,
                )
            )
        return finalize_bars(bars, start_date, end_date)
