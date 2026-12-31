"""Offline tests for Twelve Data / Massive / unavailable price adapters.

Fixture payloads via httpx MockTransport; pacing uses an injected fake
clock/sleeper so no test actually sleeps and no network is touched.
"""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

import httpx
import pytest
from pydantic import SecretStr

from app.contracts.canonical import MarketDataSource
from app.core.config import settings
from app.modules.m1_acquisition.adapters.massive_price_source import MassivePriceSource
from app.modules.m1_acquisition.adapters.twelve_data_price_source import (
    TwelveDataPriceSource,
)
from app.modules.m1_acquisition.adapters.unavailable_price_source import (
    UnavailablePriceSource,
)
from app.modules.m1_acquisition.api import (
    get_market_data_source,
    override_market_data_source,
)
from app.modules.m1_acquisition.composition import (
    build_market_data_source,
    selected_price_provider,
)
from app.modules.m1_acquisition.domain.errors import ProviderFetchError

pytestmark = pytest.mark.unit

START = date(2026, 12, 7)
END = date(2026, 12, 11)
SECRET = "test-secret-key-do-not-leak"


class FakeClock:
    """Monotonic fake clock advanced only by the fake sleeper."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


TWELVE_PAYLOAD: dict[str, object] = {
    "meta": {"symbol": "TEST", "currency": "USD", "exchange": "NASDAQ"},
    "values": [
        {
            "datetime": "2026-12-11",
            "open": "51.00000",
            "high": "52.25000",
            "low": "50.75000",
            "close": "51.50000",
            "volume": "2500",
        },
        {
            "datetime": "2026-12-10",
            "open": "50.00000",
            "high": "51.25000",
            "low": "49.75000",
            "close": "51.00000",
            "volume": "2000",
        },
    ],
    "status": "ok",
}


def test_twelve_data_parses_decimal_bars_sorted_with_placeholder_ids() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=TWELVE_PAYLOAD)

    clock = FakeClock()
    source = TwelveDataPriceSource(
        SECRET,
        http_client=_client(handler),
        sleep_fn=clock.sleep,
        clock_fn=clock.clock,
    )
    assert isinstance(source, MarketDataSource)
    assert source.provider_name == "twelve_data"
    assert source.health_check() is True
    assert "no redistribution" in source.licence_tier_note

    bars = source.fetch_daily_prices(
        "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
    )
    assert [bar.trade_date for bar in bars] == [date(2026, 12, 10), date(2026, 12, 11)]
    assert bars[-1].close == Decimal("51.50000")
    assert isinstance(bars[-1].close, Decimal)
    assert bars[-1].volume == 2500
    assert bars[-1].provider == "twelve_data"
    assert bars[-1].currency == "USD"
    # Placeholder ids: ingest rewrites them before storage.
    assert bars[-1].instrument_id == "unresolved:TEST"
    assert bars[-1].company_id == "unresolved"

    params = seen[0].url.params
    assert params["symbol"] == "TEST"
    assert params["interval"] == "1day"
    assert params["start_date"] == "2026-12-07"
    assert params["end_date"] == "2026-12-11"
    assert params["apikey"] == SECRET
    assert params["adjust"] == "none"  # explicit unadjusted, not provider default
    assert bars[-1].adjustment == "unadjusted"
    assert bars[-1].exchange_mic == "XNAS"
    assert bars[-1].retrieved_at is not None


def test_twelve_data_status_error_payload_fails_closed_without_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"status": "error", "code": 429, "message": f"slow down {SECRET}"},
        )

    source = TwelveDataPriceSource(SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)
    with pytest.raises(ProviderFetchError) as exc_info:
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )
    assert "429" in str(exc_info.value)
    assert SECRET not in str(exc_info.value)


def test_twelve_data_transport_error_never_leaks_key_in_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"failed {request.url}", request=request)

    clock = FakeClock()
    source = TwelveDataPriceSource(
        SECRET,
        http_client=_client(handler),
        sleep_fn=clock.sleep,
        clock_fn=clock.clock,
    )
    with pytest.raises(ProviderFetchError) as exc_info:
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )
    assert SECRET not in str(exc_info.value)
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None or SECRET not in str(exc_info.value.__context__)


def test_twelve_data_missing_key_unhealthy_and_fetch_raises() -> None:
    source = TwelveDataPriceSource("", http_client=_client(lambda r: httpx.Response(200)))
    assert source.health_check() is False
    with pytest.raises(ProviderFetchError, match="not configured"):
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )


def test_twelve_data_empty_values_returns_no_bars() -> None:
    source = TwelveDataPriceSource(
        SECRET,
        http_client=_client(
            lambda r: httpx.Response(200, json={"meta": {}, "values": [], "status": "ok"})
        ),
        sleep_fn=lambda _s: None,
    )
    assert (
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )
        == []
    )


def test_price_adapter_pacing_waits_min_interval_between_calls() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=TWELVE_PAYLOAD)

    clock = FakeClock()
    source = TwelveDataPriceSource(
        SECRET,
        min_interval_seconds=8.0,
        http_client=_client(handler),
        sleep_fn=clock.sleep,
        clock_fn=clock.clock,
    )
    source.fetch_daily_prices(
        "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
    )
    source.fetch_daily_prices(
        "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
    )
    assert calls == 2
    assert clock.sleeps == [8.0]


def test_price_adapter_retries_once_on_429_then_succeeds() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, json={"status": "error", "code": 429})
        return httpx.Response(200, json=TWELVE_PAYLOAD)

    clock = FakeClock()
    source = TwelveDataPriceSource(
        SECRET,
        min_interval_seconds=8.0,
        http_client=_client(handler),
        sleep_fn=clock.sleep,
        clock_fn=clock.clock,
    )
    bars = source.fetch_daily_prices(
        "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
    )
    assert len(bars) == 2
    assert calls == 2
    assert clock.sleeps  # retry pause happened on the fake clock


MASSIVE_PAYLOAD: dict[str, object] = {
    "ticker": "TEST",
    "status": "OK",
    "resultsCount": 2,
    "results": [
        {
            "t": 1796965200000,  # 2026-12-11 00:00 America/New_York daily aggregate start
            "o": 51.0,
            "h": 52.25,
            "l": 50.75,
            "c": 51.5,
            "v": 2500.0,
        },
        {
            "t": 1796878800000,  # 2026-12-10 00:00 America/New_York
            "o": 50.0,
            "h": 51.25,
            "l": 49.75,
            "c": 51.0,
            "v": 2000.0,
        },
    ],
}


def test_massive_parses_bars_with_bearer_key_and_clamped_range() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=MASSIVE_PAYLOAD)

    clock = FakeClock()
    source = MassivePriceSource(
        SECRET,
        http_client=_client(handler),
        sleep_fn=clock.sleep,
        clock_fn=clock.clock,
    )
    assert isinstance(source, MarketDataSource)
    assert source.provider_name == "massive"
    assert source.health_check() is True
    assert "no redistribution" in source.licence_tier_note

    # Ask for 5 years like ingest does; free tier clamps to ~2 years.
    bars = source.fetch_daily_prices(
        "TEST",
        "US",
        date(2021, 12, 11),
        END,
        expected_currency="USD",
        expected_exchange_mic="XNAS",
    )
    assert len(bars) == 2
    assert bars[-1].close == Decimal("51.5")
    assert bars[-1].volume == 2500
    assert bars[-1].provider == "massive"
    assert bars[-1].instrument_id == "unresolved:TEST"

    request = seen[0]
    assert request.headers["Authorization"] == f"Bearer {SECRET}"
    assert SECRET not in str(request.url)
    assert "/v2/aggs/ticker/TEST/range/1/day/" in str(request.url)
    assert request.url.params["adjusted"] == "false"
    path_dates = str(request.url.path).split("/")[-2:]
    clamped_start = date.fromisoformat(path_dates[0])
    assert (END - clamped_start).days <= 730


def test_massive_429_after_retry_fails_closed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"status": "ERROR", "error": "rate limited"})

    clock = FakeClock()
    source = MassivePriceSource(
        SECRET,
        min_interval_seconds=13.0,
        http_client=_client(handler),
        sleep_fn=clock.sleep,
        clock_fn=clock.clock,
    )
    with pytest.raises(ProviderFetchError) as exc_info:
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )
    assert SECRET not in str(exc_info.value)


def test_massive_no_results_returns_no_bars() -> None:
    source = MassivePriceSource(
        SECRET,
        http_client=_client(
            lambda r: httpx.Response(
                200, json={"ticker": "TEST", "status": "OK", "resultsCount": 0}
            )
        ),
        sleep_fn=lambda _s: None,
    )
    assert (
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )
        == []
    )


def test_unavailable_source_is_honest_and_empty() -> None:
    source = UnavailablePriceSource()
    assert isinstance(source, MarketDataSource)
    assert source.provider_name == "none-configured"
    assert source.health_check() is False
    assert (
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )
        == []
    )
    assert "Not available" in source.licence_tier_note


def test_selection_none_missing_key_and_unknown_fail_closed() -> None:
    config: dict[str, object] = {"price": {"provider": "none"}}
    none_source = build_market_data_source(
        settings_provider="none",
        twelve_data_api_key="",
        massive_api_key="",
        config=config,
    )
    assert isinstance(none_source, UnavailablePriceSource)
    assert none_source.provider_name == "none-configured"

    missing_key = build_market_data_source(
        settings_provider="twelve_data",
        twelve_data_api_key="",
        massive_api_key="",
        config=config,
    )
    assert isinstance(missing_key, UnavailablePriceSource)
    assert missing_key.provider_name == "twelve_data-unconfigured"
    assert missing_key.health_check() is False

    unknown = build_market_data_source(
        settings_provider="yahoo",
        twelve_data_api_key="",
        massive_api_key="",
        config=config,
    )
    assert isinstance(unknown, UnavailablePriceSource)
    assert unknown.health_check() is False


def test_selection_env_wins_over_yaml_and_yaml_used_otherwise() -> None:
    config: dict[str, object] = {
        "price": {
            "provider": "massive",
            "timeout_seconds": 10,
            "max_retries": 1,
            "max_response_bytes": 5242880,
            "twelve_data": {
                "base_url": "https://api.twelvedata.com",
                "min_interval_seconds": 8,
                "daily_call_quota": 800,
                "max_output_size": 5000,
            },
            "massive": {
                "base_url": "https://api.massive.com",
                "min_interval_seconds": 13,
                "daily_call_quota": 500,
                "max_history_days": 729,
                "page_limit": 50000,
                "supported_exchange_mics": ["XNAS", "XNYS"],
            },
        }
    }
    assert selected_price_provider("twelve_data", config) == "twelve_data"
    assert selected_price_provider("none", config) == "none"  # explicit env none overrides YAML
    assert selected_price_provider("", config) == "massive"  # unset env uses YAML
    env_source = build_market_data_source(
        settings_provider="twelve_data",
        twelve_data_api_key=SECRET,
        massive_api_key=SECRET,
        config=config,
    )
    assert isinstance(env_source, TwelveDataPriceSource)
    yaml_source = build_market_data_source(
        settings_provider="",
        twelve_data_api_key="",
        massive_api_key=SECRET,
        config=config,
    )
    assert isinstance(yaml_source, MassivePriceSource)


def test_get_market_data_source_default_is_unavailable_and_override_works(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "price_provider", "none")
    monkeypatch.setattr(settings, "twelve_data_api_key", SecretStr(""))
    monkeypatch.setattr(settings, "massive_api_key", SecretStr(""))
    try:
        first = get_market_data_source()
        second = get_market_data_source()
        assert first is second  # pacing clock shared across requests
        assert isinstance(first, UnavailablePriceSource)
        assert first.provider_name == "none-configured"
        assert first.health_check() is False

        fake = UnavailablePriceSource("test-override")
        override_market_data_source(fake)
        assert get_market_data_source() is fake
    finally:
        override_market_data_source(None)


def test_parse_volume_missing_is_explicit_never_zero() -> None:
    """AUD-048h: absent volume fails closed; a reported 0 stays 0."""
    from app.modules.m1_acquisition.adapters.payload_parsing import parse_volume

    for missing in (None, "", "   "):
        with pytest.raises(ProviderFetchError, match="missing or invalid volume"):
            parse_volume("test-provider", missing)
    assert parse_volume("test-provider", 0) == 0
    assert parse_volume("test-provider", "2500") == 2500
    with pytest.raises(ProviderFetchError, match="negative volume"):
        parse_volume("test-provider", -1)
