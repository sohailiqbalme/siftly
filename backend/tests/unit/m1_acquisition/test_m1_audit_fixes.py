"""Regression tests for the 2026-12-12 M1 price/macro audit findings.

Offline only: httpx MockTransport fixtures, fake clocks, no network.
"""

import threading
import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from app.contracts.canonical import PriceBar
from app.contracts.macro import MacroIndicator, MacroSnapshot, MacroUnavailable
from app.core.config import Settings, load_domain_config
from app.modules.m1_acquisition.adapters.bea_macro_source import BeaMacroSource
from app.modules.m1_acquisition.adapters.bls_macro_source import BlsMacroSource
from app.modules.m1_acquisition.adapters.massive_price_source import MassivePriceSource
from app.modules.m1_acquisition.adapters.provider_http import ProviderHttpClient
from app.modules.m1_acquisition.adapters.treasury_macro_source import TreasuryMacroSource
from app.modules.m1_acquisition.adapters.twelve_data_price_source import TwelveDataPriceSource
from app.modules.m1_acquisition.adapters.unavailable_price_source import UnavailablePriceSource
from app.modules.m1_acquisition.composition import (
    build_macro_service,
    build_market_data_source,
    selected_price_provider,
)
from app.modules.m1_acquisition.domain.errors import ProviderFetchError
from app.modules.m1_acquisition.domain.macro_service import MacroService
from app.modules.m1_acquisition.domain.price_policy import PricePolicy, price_policy_from_config

pytestmark = pytest.mark.unit

START = date(2026, 12, 7)
END = date(2026, 12, 11)
RETRIEVED = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)
SECRET = "audit-test-secret-key"


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _twelve_payload(meta: dict[str, object]) -> dict[str, object]:
    return {
        "meta": meta,
        "values": [
            {
                "datetime": "2026-12-11",
                "open": "51.0",
                "high": "52.0",
                "low": "50.0",
                "close": "51.5",
                "volume": "2500",
            }
        ],
        "status": "ok",
    }


def _twelve(meta: dict[str, object]) -> TwelveDataPriceSource:
    return TwelveDataPriceSource(
        SECRET,
        http_client=_client(lambda r: httpx.Response(200, json=_twelve_payload(meta))),
        sleep_fn=lambda _s: None,
    )


# --- Finding 4: price identity ---------------------------------------------


@pytest.mark.parametrize(
    "meta",
    [
        {"symbol": "OTHER", "currency": "USD", "exchange": "NASDAQ"},
        {"symbol": "TEST", "currency": "EUR", "exchange": "NASDAQ"},
        {"symbol": "TEST", "exchange": "NASDAQ"},  # missing currency
        {"symbol": "TEST", "currency": "USD", "exchange": "NYSE"},  # wrong exchange
        {"symbol": "TEST", "currency": "USD"},  # unverifiable exchange
        {"currency": "USD", "exchange": "NASDAQ"},  # missing symbol
    ],
)
def test_twelve_data_identity_mismatch_fails_closed(meta: dict[str, object]) -> None:
    with pytest.raises(ProviderFetchError):
        _twelve(meta).fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )


def test_twelve_data_non_us_listing_verified_in_its_own_currency() -> None:
    source = _twelve({"symbol": "ENGRO", "currency": "PKR", "exchange": "PSX"})
    bars = source.fetch_daily_prices(
        "ENGRO", "PK", START, END, expected_currency="PKR", expected_exchange_mic="XPAK"
    )
    assert len(bars) == 1
    assert bars[0].currency == "PKR"  # never relabelled to USD
    assert bars[0].exchange_mic == "XPAK"
    assert bars[0].market_code == "PK"


def test_massive_rejects_non_us_identity_before_any_call() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"ticker": "ENGRO", "status": "OK", "results": []})

    source = MassivePriceSource(SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)
    with pytest.raises(ProviderFetchError):
        source.fetch_daily_prices(
            "ENGRO", "PK", START, END, expected_currency="PKR", expected_exchange_mic="XPAK"
        )
    with pytest.raises(ProviderFetchError):
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="EUR", expected_exchange_mic="XNAS"
        )
    with pytest.raises(ProviderFetchError):
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XPAK"
        )
    assert calls == 0


def test_massive_ticker_mismatch_fails_closed() -> None:
    source = MassivePriceSource(
        SECRET,
        http_client=_client(
            lambda r: httpx.Response(200, json={"ticker": "OTHER", "status": "OK", "results": []})
        ),
        sleep_fn=lambda _s: None,
    )
    with pytest.raises(ProviderFetchError):
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )


# --- Finding 6: completed-session calendar ----------------------------------


def _us_policy() -> PricePolicy:
    return price_policy_from_config(
        {
            "price": {
                "markets": {
                    "US": {
                        "timezone": "America/New_York",
                        "session_close": "16:00",
                        "provider_delay_minutes": 60,
                        "trading_weekdays": [0, 1, 2, 3, 4],
                    }
                }
            }
        }
    )


def test_completed_session_excludes_incomplete_current_session() -> None:
    policy = _us_policy()
    # Friday 2026-12-11 15:00 ET (20:00 UTC): session still open -> Thursday.
    assert policy.latest_completed_session("US", datetime(2026, 12, 11, 20, 0, tzinfo=UTC)) == date(
        2026, 12, 10
    )
    # Friday 16:30 ET: closed but inside the 60-minute provider delay.
    assert policy.latest_completed_session(
        "US", datetime(2026, 12, 11, 21, 30, tzinfo=UTC)
    ) == date(2026, 12, 10)
    # Friday 17:30 ET: closed + delay elapsed -> Friday is completed.
    assert policy.latest_completed_session(
        "US", datetime(2026, 12, 11, 22, 30, tzinfo=UTC)
    ) == date(2026, 12, 11)
    # Saturday: still Friday.
    assert policy.latest_completed_session("US", datetime(2026, 12, 12, 15, 0, tzinfo=UTC)) == date(
        2026, 12, 11
    )
    # Unknown market fails closed to yesterday (UTC).
    assert policy.latest_completed_session("PK", datetime(2026, 12, 12, 15, 0, tzinfo=UTC)) == date(
        2026, 12, 11
    )


# --- Finding 9: BEA exact matching / validation / containment ----------------


def _bea_rows(rows: list[tuple[str, str, str, str]]) -> dict[str, object]:
    return {
        "BEAAPI": {
            "Results": {
                "Data": [
                    {
                        "LineDescription": description,
                        "SeriesCode": series_code,
                        "TimePeriod": period,
                        "DataValue": value,
                    }
                    for description, series_code, period, value in rows
                ]
            }
        }
    }


def _bea_source(pce_rows: list[tuple[str, str, str, str]]) -> BeaMacroSource:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("TableName") == "T10101":
            return httpx.Response(
                200,
                json=_bea_rows([("Gross domestic product", "A191RL", "2026Q3", "2.8")]),
            )
        return httpx.Response(200, json=_bea_rows(pce_rows))

    return BeaMacroSource(api_key=SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)


def test_bea_month_13_and_substring_decoys_never_become_figures() -> None:
    source = _bea_source(
        [
            # Substring decoy: contains the core description but is not exact.
            (
                "Personal consumption expenditures excluding food and energy services",
                "DECOY",
                "2026M10",
                "999.0",
            ),
            ("Personal consumption expenditures", "DPCER", "2026M13", "999.0"),
            ("Personal consumption expenditures", "DPCER", "2026M00", "999.0"),
            ("Personal consumption expenditures", "DPCER", "2025M10", "120.0"),
            ("Personal consumption expenditures", "DPCER", "2026M10", "123.6"),
        ]
    )
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {i.id: i for i in snapshot.indicators}
    assert by_id["pce_yoy"].value == "3.0"
    # Core PCE has only the decoy row: unavailable, GDP/PCE unaffected.
    assert "core_pce_yoy" not in by_id
    assert by_id["real_gdp_growth"].value == "2.8"
    unavailable = {u.id: u.reason_code for u in snapshot.unavailable}
    assert unavailable == {"core_pce_yoy": "insufficient_data"}


def test_bea_duplicate_conflicting_series_fails_only_that_indicator() -> None:
    source = _bea_source(
        [
            ("Personal consumption expenditures", "DPCER", "2025M10", "120.0"),
            ("Personal consumption expenditures", "DPCER", "2026M10", "123.6"),
            ("Personal consumption expenditures", "DPCER", "2026M10", "130.0"),
            (
                "Personal consumption expenditures excluding food and energy",
                "DPCCRG",
                "2025M10",
                "125.0",
            ),
            (
                "Personal consumption expenditures excluding food and energy",
                "DPCCRG",
                "2026M10",
                "128.75",
            ),
        ]
    )
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {i.id: i for i in snapshot.indicators}
    assert "pce_yoy" not in by_id
    assert by_id["core_pce_yoy"].value == "3.0"
    assert by_id["real_gdp_growth"].value == "2.8"
    unavailable = {u.id: u.reason_code for u in snapshot.unavailable}
    assert unavailable == {"pce_yoy": "duplicate_series"}


def test_bls_duplicate_series_and_future_rows_fail_closed_per_indicator() -> None:
    def series(series_id: str, points: list[tuple[str, str, str]]) -> dict[str, object]:
        return {
            "seriesID": series_id,
            "data": [{"year": y, "period": p, "periodName": "", "value": v} for y, p, v in points],
        }

    payload = {
        "status": "REQUEST_SUCCEEDED",
        "Results": {
            "series": [
                series("CUUR0000SA0", [("2026", "M10", "330.0"), ("2025", "M10", "320.0")]),
                series("CUUR0000SA0", [("2026", "M10", "999.0")]),  # duplicate series
                series(
                    "CUUR0000SA0L1E",
                    [("2027", "M01", "999.0"), ("2026", "M10", "334.0"), ("2025", "M10", "325.0")],
                ),
                series("LNS14000000", [("2026", "M10", "4.1")]),
            ]
        },
    }
    source = BlsMacroSource(
        http_client=_client(lambda r: httpx.Response(200, json=payload)),
        sleep_fn=lambda _s: None,
    )
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {i.id: i for i in snapshot.indicators}
    assert "cpi_yoy" not in by_id
    assert by_id["core_cpi_yoy"].period == "2026-10"  # future row ignored
    assert by_id["unemployment_rate"].value == "4.1"
    unavailable = {u.id: u.reason_code for u in snapshot.unavailable}
    assert unavailable == {"cpi_yoy": "duplicate_series"}


# --- Findings 10/15/18: macro validation, cache, market ----------------------


class _StubMacroSource:
    def __init__(
        self,
        snapshot: MacroSnapshot,
        *,
        ids: tuple[str, ...] = ("cpi_yoy",),
        delay: float = 0.0,
    ) -> None:
        self._snapshot = snapshot
        self._ids = ids
        self._delay = delay
        self.calls = 0
        self.closed = False

    @property
    def source_name(self) -> str:
        return "BLS"

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        return self._ids

    @property
    def market_code(self) -> str:
        return "US"

    def close(self) -> None:
        self.closed = True

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        self.calls += 1
        if self._delay:
            time.sleep(self._delay)
        return self._snapshot


def _indicator(**overrides: object) -> MacroIndicator:
    values: dict[str, object] = {
        "id": "cpi_yoy",
        "source": "BLS",
        "value": "3.1",
        "unit": "percent",
        "period": "2026-10",
        "observed_on": date(2026, 10, 31),
        "retrieved_at": RETRIEVED,
        "derived": True,
    }
    values.update(overrides)
    return MacroIndicator(**values)  # type: ignore[arg-type]


def test_macro_service_rejects_future_implausible_and_stale_values() -> None:
    cases = [
        (_indicator(observed_on=date(2027, 1, 31), period="2027-01"), "future_observation"),
        (_indicator(value="999.0"), "implausible_value"),
        (_indicator(observed_on=date(2020, 1, 31), period="2020-01"), "stale_observation"),
        (_indicator(unit="index"), "invalid_observation"),
    ]
    for indicator, reason_code in cases:
        service = MacroService(
            [_StubMacroSource(MacroSnapshot(indicators=[indicator]))],
            cache_ttl_seconds=0,
            freshness_days={"cpi_yoy": 120},
            plausible_ranges={"cpi_yoy": (Decimal("-10"), Decimal("30"))},
            now_fn=lambda: RETRIEVED,
        )
        snapshot = service.get_snapshot()
        assert snapshot.indicators == []
        reasons = {u.id: u.reason_code for u in snapshot.unavailable}
        assert reasons["cpi_yoy"] == reason_code
        assert all("API_KEY" not in code and " " not in code for code in reasons.values())


def test_macro_unsupported_market_never_relabels_us_data() -> None:
    stub = _StubMacroSource(MacroSnapshot(indicators=[_indicator()]))
    service = MacroService([stub], cache_ttl_seconds=0, now_fn=lambda: RETRIEVED)
    snapshot = service.get_snapshot("PK")
    assert stub.calls == 0
    assert snapshot.market_code == "PK"
    assert snapshot.indicators == []
    assert {u.reason_code for u in snapshot.unavailable} == {"unsupported_market"}
    assert all(u.market_code == "PK" for u in snapshot.unavailable)


def test_macro_cache_single_flight_and_negative_ttl() -> None:
    stub = _StubMacroSource(
        MacroSnapshot(
            indicators=[],
            unavailable=[
                MacroUnavailable(id="cpi_yoy", source="BLS", reason_code="source_unavailable")
            ],
        ),
        delay=0.2,
    )
    clock = {"now": 0.0}
    service = MacroService(
        [stub],
        cache_ttl_seconds=21600,
        negative_cache_ttl_seconds=300,
        clock_fn=lambda: clock["now"],
        now_fn=lambda: RETRIEVED,
    )
    results: list[MacroSnapshot] = []
    threads = [
        threading.Thread(target=lambda: results.append(service.get_snapshot())) for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert stub.calls == 1  # single-flight: one fetch for four callers
    assert len(results) == 4
    # Partial/failed snapshot: negative TTL, not the full 6h.
    clock["now"] = 301.0
    service.get_snapshot()
    assert stub.calls == 2
    service.close()
    assert stub.closed is True


def test_macro_cache_stamped_after_fetch_completes() -> None:
    clock = {"now": 0.0}

    class SlowSource(_StubMacroSource):
        def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
            clock["now"] = 100.0  # fetch itself takes 100s of clock time
            return super().fetch_snapshot(retrieved_at)

    stub = SlowSource(MacroSnapshot(indicators=[_indicator()]))
    service = MacroService(
        [stub],
        cache_ttl_seconds=150,
        clock_fn=lambda: clock["now"],
        now_fn=lambda: RETRIEVED,
    )
    service.get_snapshot()
    clock["now"] = 200.0  # 100s after completion: still inside TTL
    service.get_snapshot()
    assert stub.calls == 1


# --- Findings 14/19/21: quota, config validation, transport ------------------


def test_provider_daily_quota_guard_fails_closed() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"ok": True})

    http = ProviderHttpClient(
        "test",
        daily_call_quota=2,
        http_client=_client(handler),
        sleep_fn=lambda _s: None,
        now_fn=lambda: RETRIEVED,
    )
    http.get("https://example.test/a")
    http.get("https://example.test/b")
    with pytest.raises(ProviderFetchError, match="quota"):
        http.get("https://example.test/c")
    assert calls == 2


def test_provider_response_size_cap_and_malformed_payload() -> None:
    http = ProviderHttpClient(
        "test",
        max_response_bytes=16,
        http_client=_client(lambda r: httpx.Response(200, content=b"x" * 100)),
        sleep_fn=lambda _s: None,
    )
    with pytest.raises(ProviderFetchError, match="size cap"):
        http.get("https://example.test/big")

    source = _twelve({"symbol": "TEST", "currency": "USD", "exchange": "NASDAQ"})
    source._http = ProviderHttpClient(  # noqa: SLF001 - test wiring
        "twelve_data",
        http_client=_client(lambda r: httpx.Response(200, content=b"not json")),
        sleep_fn=lambda _s: None,
    )
    with pytest.raises(ProviderFetchError, match="not valid JSON"):
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="XNAS"
        )


def test_retry_after_http_date_and_too_long_wait() -> None:
    calls = 0
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                429, headers={"Retry-After": "Sat, 12 Dec 2026 09:00:05 GMT"}, json={}
            )
        return httpx.Response(200, json={"ok": True})

    http = ProviderHttpClient(
        "test",
        max_retries=1,
        http_client=_client(handler),
        sleep_fn=sleeps.append,
        now_fn=lambda: RETRIEVED,
    )
    assert http.get("https://example.test/").status_code == 200
    assert sleeps == [5.0]

    def long_wait(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "3600"}, json={})

    http = ProviderHttpClient(
        "test",
        max_retries=3,
        http_client=_client(long_wait),
        sleep_fn=sleeps.append,
        now_fn=lambda: RETRIEVED,
    )
    # A Retry-After beyond the cap is not waited out: 429 returns at once.
    assert http.get("https://example.test/").status_code == 429


def test_adapter_client_lifecycle_owned_vs_injected() -> None:
    injected = _client(lambda r: httpx.Response(200, json={}))
    http = ProviderHttpClient("test", http_client=injected, sleep_fn=lambda _s: None)
    http.close()
    http.close()  # idempotent
    assert injected.is_closed is False  # injected client stays the caller's

    owned = ProviderHttpClient("test", sleep_fn=lambda _s: None)
    owned.close()
    owned.close()
    assert owned._client.is_closed is True  # noqa: SLF001


def _full_price_config() -> dict[str, object]:
    return {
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
                "supported_exchange_mics": ["XNAS"],
            },
        }
    }


def test_price_provider_precedence_and_malformed_config_fail_closed() -> None:
    config = _full_price_config()
    assert selected_price_provider("", config) == "massive"  # YAML
    assert selected_price_provider("none", config) == "none"  # explicit env off
    assert selected_price_provider("twelve_data", config) == "twelve_data"  # env wins
    assert selected_price_provider("bogus", config) == "bogus"  # unknown, no fallback

    for bad_config in (None, {}, {"price": {"provider": "twelve_data"}}):
        source = build_market_data_source(
            settings_provider="twelve_data",
            twelve_data_api_key=SECRET,
            massive_api_key="",
            config=bad_config,
        )
        assert isinstance(source, UnavailablePriceSource)
        assert source.health_check() is False

    bad_url = _full_price_config()
    price = bad_url["price"]
    assert isinstance(price, dict)
    twelve = price["twelve_data"]
    assert isinstance(twelve, dict)
    twelve["base_url"] = "http://api.twelvedata.com"  # not https
    source = build_market_data_source(
        settings_provider="twelve_data",
        twelve_data_api_key=SECRET,
        massive_api_key="",
        config=bad_url,
    )
    assert isinstance(source, UnavailablePriceSource)

    bad_number = _full_price_config()
    price = bad_number["price"]
    assert isinstance(price, dict)
    price["timeout_seconds"] = 99999
    source = build_market_data_source(
        settings_provider="massive",
        twelve_data_api_key="",
        massive_api_key=SECRET,
        config=bad_number,
    )
    assert isinstance(source, UnavailablePriceSource)

    macro = build_macro_service(bls_api_key="", bea_api_key="", config=None)
    snapshot = macro.get_snapshot()
    assert snapshot.indicators == []
    assert {u.reason_code for u in snapshot.unavailable} == {"not_configured"}


def test_malformed_providers_yaml_fails_closed_not_crash(tmp_path: Path) -> None:
    (tmp_path / "providers.yaml").write_text("price: [unclosed\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid YAML"):
        load_domain_config("providers.yaml", config_dir=tmp_path)
    (tmp_path / "dup.yaml").write_text("a: 1\na: 2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid YAML"):
        load_domain_config("dup.yaml", config_dir=tmp_path)
    with pytest.raises(ValueError, match="plain YAML name"):
        load_domain_config("../providers.yaml", config_dir=tmp_path)


def test_settings_numeric_and_url_validation() -> None:
    with pytest.raises(ValueError):
        Settings(sec_rate_limit_per_second=11)
    with pytest.raises(ValueError):
        Settings(backend_port=70000)
    with pytest.raises(ValueError):
        Settings(session_expire_minutes=0)
    with pytest.raises(ValueError):
        Settings(frontend_url="not-a-url")
    assert Settings(price_provider=" Twelve_Data ").price_provider == "twelve_data"
    assert not hasattr(Settings(), "llm_provider")


def test_treasury_future_and_conflicting_entries_are_dropped() -> None:
    payload = b"""<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
      xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
      <entry><content type="application/xml"><m:properties>
        <d:NEW_DATE>2026-12-11T00:00:00</d:NEW_DATE>
        <d:BC_2YEAR>4.74</d:BC_2YEAR><d:BC_10YEAR>4.88</d:BC_10YEAR>
      </m:properties></content></entry>
      <entry><content type="application/xml"><m:properties>
        <d:NEW_DATE>2027-01-04T00:00:00</d:NEW_DATE>
        <d:BC_2YEAR>9.99</d:BC_2YEAR><d:BC_10YEAR>9.99</d:BC_10YEAR>
      </m:properties></content></entry>
    </feed>"""
    source = TreasuryMacroSource(
        yield_curve_url="https://home.treasury.gov/yield?month={month}",
        http_client=_client(lambda r: httpx.Response(200, content=payload)),
        sleep_fn=lambda _s: None,
    )
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {i.id: i for i in snapshot.indicators}
    assert by_id["treasury_2y"].value == "4.74"
    assert by_id["treasury_2y"].observed_on == date(2026, 12, 11)
    assert by_id["treasury_2y"].market_code == "US"


# --- Finding 7: price-metric provenance (M3 inputs/outcome) ------------------


def _bar(
    close: str,
    trade_date: date,
    *,
    provider: str = "twelve_data",
    currency: str = "USD",
) -> PriceBar:
    return PriceBar(
        instrument_id="us:XNAS:TEST",
        company_id="comp-test",
        trade_date=trade_date,
        currency=currency,
        open=Decimal(close),
        high=Decimal(close),
        low=Decimal(close),
        close=Decimal(close),
        volume=100,
        provider=provider,
        adjustment="unadjusted",
        retrieved_at=RETRIEVED,
        symbol="TEST",
        exchange_mic="XNAS",
        market_code="US",
    )


def test_resolve_latest_close_freshness_currency_precedence_conflict() -> None:
    from app.modules.m3_analysis.domain.inputs import resolve_latest_close

    period_end = date(2026, 9, 30)
    # Freshness: a close months before period end is not usable.
    assert resolve_latest_close((_bar("100", date(2026, 1, 5)),), period_end) is None
    # Currency compatibility.
    assert (
        resolve_latest_close(
            (_bar("100", date(2026, 9, 29), currency="PKR"),),
            period_end,
            statement_currency="USD",
        )
        is None
    )
    # Provider precedence wins deterministically on the same date.
    priced = resolve_latest_close(
        (
            _bar("101", date(2026, 9, 29), provider="massive"),
            _bar("100", date(2026, 9, 29), provider="twelve_data"),
        ),
        period_end,
    )
    assert priced is not None
    assert priced == Decimal("100")
    assert priced.provenance.provider == "twelve_data"
    assert priced.provenance.trade_date == date(2026, 9, 29)
    assert priced.provenance.currency == "USD"
    assert priced.provenance.adjustment == "unadjusted"
    # Conflicting closes with no precedence winner fail closed.
    assert (
        resolve_latest_close(
            (
                _bar("100", date(2026, 9, 29), provider="vendor_a"),
                _bar("101", date(2026, 9, 29), provider="vendor_b"),
            ),
            period_end,
        )
        is None
    )
    # Fake-provider and zero bars never feed metrics.
    assert (
        resolve_latest_close(
            (_bar("100", date(2026, 9, 29), provider="FAKE_TEST_PROVIDER"),), period_end
        )
        is None
    )
    assert resolve_latest_close((_bar("0", date(2026, 9, 29)),), period_end) is None


def test_price_metric_evidence_carries_provenance_and_currency_gate() -> None:
    from app.contracts.canonical import FinancialStatement
    from app.modules.m3_analysis.domain.inputs import resolve_latest_close
    from app.modules.m3_analysis.domain.outcome import build_computed_result
    from app.modules.m3_analysis.domain.registry import metric_definitions

    statement = FinancialStatement(
        statement_id="stmt-1",
        company_id="comp-test",
        filing_type="10-K",
        period_end=date(2026, 9, 30),
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference="accn-1",
        filed_at=datetime(2026, 10, 15, tzinfo=UTC),
        items={"net_income": Decimal("120"), "shares_outstanding": Decimal("10")},
    )
    definition = next(d for d in metric_definitions() if d.metric_id == "MET-020")
    priced = resolve_latest_close((_bar("100", date(2026, 9, 29)),), statement.period_end)
    assert priced is not None
    result = build_computed_result(
        definition, statement, Decimal("10"), statement.items, None, priced
    )
    assert result.status == "computed"
    inputs = result.evidence.inputs
    assert inputs["share_price_provider"] == "twelve_data"
    assert inputs["share_price_trade_date"] == "2026-09-29"
    assert inputs["share_price_currency"] == "USD"
    assert inputs["share_price_adjustment"] == "unadjusted"
    assert "share_price_retrieved_at" in inputs

    pkr_priced = resolve_latest_close(
        (_bar("100", date(2026, 9, 29), currency="PKR"),), statement.period_end
    )
    assert pkr_priced is not None
    gated = build_computed_result(
        definition, statement, Decimal("10"), statement.items, None, pkr_priced
    )
    assert gated.status == "insufficient_data"
    assert gated.value is None
    assert gated.reason is not None and "currency" in gated.reason
    # Non-price metrics are not gated by a mismatched price.
    margin = next(d for d in metric_definitions() if d.metric_id == "MET-005")
    ungated = build_computed_result(
        margin, statement, Decimal("0.1"), statement.items, None, pkr_priced
    )
    assert ungated.status == "computed"


def test_completed_session_policy_defaults_fail_closed() -> None:
    policy = PricePolicy()
    assert policy.latest_completed_session("US", datetime(2026, 12, 12, 15, 0, tzinfo=UTC)) == date(
        2026, 12, 11
    )
    assert policy.provider_rank("twelve_data") < policy.provider_rank("unknown")
    assert RETRIEVED + timedelta(days=1) > RETRIEVED


def test_massive_without_explicit_mic_fails_closed_before_any_call() -> None:
    """Massive aggregates carry no exchange: no stated MIC, no stamped MIC."""
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"ticker": "TEST", "status": "OK", "results": []})

    source = MassivePriceSource(SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)
    with pytest.raises(ProviderFetchError, match="explicit listing exchange MIC"):
        source.fetch_daily_prices("TEST", "US", START, END, expected_currency="USD")
    with pytest.raises(ProviderFetchError, match="explicit listing exchange MIC"):
        source.fetch_daily_prices(
            "TEST", "US", START, END, expected_currency="USD", expected_exchange_mic="  "
        )
    assert calls == 0
