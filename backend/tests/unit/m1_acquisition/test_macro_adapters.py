"""Offline tests for Treasury/BLS/BEA macro adapters and the macro service.

Fixture payloads via httpx MockTransport; no network, no real sleeping.
"""

import gzip
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from app.contracts.macro import MACRO_INDICATOR_IDS, MacroSnapshot
from app.modules.m1_acquisition.adapters.bea_macro_source import BeaMacroSource
from app.modules.m1_acquisition.adapters.bls_macro_source import BlsMacroSource
from app.modules.m1_acquisition.adapters.treasury_macro_source import (
    TreasuryMacroSource,
)
from app.modules.m1_acquisition.domain.macro_service import MacroService

pytestmark = pytest.mark.unit

RETRIEVED = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)
SECRET = "test-secret-key-do-not-leak"


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


TREASURY_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:d="http://schemas.microsoft.com/ado/2007/08/dataservices"
      xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">
  <entry><content type="application/xml"><m:properties>
    <d:NEW_DATE>2026-12-10T00:00:00</d:NEW_DATE>
    <d:BC_2YEAR>4.78</d:BC_2YEAR><d:BC_10YEAR>4.93</d:BC_10YEAR>
  </m:properties></content></entry>
  <entry><content type="application/xml"><m:properties>
    <d:NEW_DATE>2026-12-11T00:00:00</d:NEW_DATE>
    <d:BC_2YEAR>4.74</d:BC_2YEAR><d:BC_10YEAR>4.88</d:BC_10YEAR>
  </m:properties></content></entry>
</feed>
"""

TREASURY_HTML = b"""<html><body><table>
<tr><th>Date</th><th>1 Mo</th><th>2 Yr</th><th>10 Yr</th><th>30 Yr</th></tr>
<tr><td>12/10/2026</td><td>4.30</td><td>4.78</td><td>4.93</td><td>5.30</td></tr>
<tr><td>12/11/2026</td><td>4.29</td><td>4.74</td><td>4.88</td><td>5.26</td></tr>
</table></body></html>
"""


@pytest.mark.parametrize("payload", [TREASURY_XML, TREASURY_HTML])
def test_treasury_parses_latest_yields_and_derived_spread(payload: bytes) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=payload)

    source = TreasuryMacroSource(
        yield_curve_url="https://home.treasury.gov/yield?month={month}",
        http_client=_client(handler),
        sleep_fn=lambda _s: None,
    )
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {indicator.id: indicator for indicator in snapshot.indicators}
    assert seen == ["https://home.treasury.gov/yield?month=202612"]
    assert by_id["treasury_2y"].value == "4.74"
    assert by_id["treasury_10y"].value == "4.88"
    assert by_id["treasury_2y"].derived is False
    spread = by_id["treasury_10y_2y_spread"]
    assert Decimal(spread.value) == Decimal("0.14")
    assert spread.derived is True
    assert spread.unit == "percentage_points"
    assert spread.period == "2026-12-11"
    assert spread.observed_on.isoformat() == "2026-12-11"
    assert spread.source == "US Treasury"
    assert spread.retrieved_at == RETRIEVED
    assert snapshot.unavailable == []


def _bls_payload() -> dict[str, object]:
    def series(series_id: str, points: list[tuple[str, str, str]]) -> dict[str, object]:
        return {
            "seriesID": series_id,
            "data": [
                {"year": year, "period": period, "periodName": "", "value": value}
                for year, period, value in points
            ],
        }

    return {
        "status": "REQUEST_SUCCEEDED",
        "Results": {
            "series": [
                series(
                    "CUUR0000SA0",
                    [
                        ("2026", "M10", "330.000"),
                        ("2025", "M10", "320.000"),
                        ("2026", "M13", "325.000"),
                    ],
                ),
                series(
                    "CUUR0000SA0L1E",
                    [("2026", "M10", "334.000"), ("2025", "M10", "325.000")],
                ),
                series(
                    "LNS14000000",
                    [("2026", "M11", "-"), ("2026", "M10", "4.100")],
                ),
            ]
        },
    }


def test_bls_v1_no_key_derives_cpi_yoy_and_reads_unemployment() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_bls_payload())

    source = BlsMacroSource(http_client=_client(handler), sleep_fn=lambda _s: None)
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {indicator.id: indicator for indicator in snapshot.indicators}

    assert "/v1/timeseries/data/" in str(seen[0].url)
    assert b"registrationkey" not in seen[0].content
    # (330/320 - 1) * 100 = 3.125 -> 3.13 at 2dp, labelled derived.
    assert by_id["cpi_yoy"].value == "3.13"
    assert by_id["cpi_yoy"].derived is True
    assert by_id["cpi_yoy"].period == "2026-10"
    assert by_id["cpi_yoy"].observed_on.isoformat() == "2026-10-31"
    assert Decimal(by_id["core_cpi_yoy"].value) == Decimal("2.77")
    # Latest unemployment skips the published "-" gap month.
    assert by_id["unemployment_rate"].value == "4.1"
    assert by_id["unemployment_rate"].derived is False
    assert by_id["unemployment_rate"].source == "BLS"
    assert snapshot.unavailable == []


def test_bls_v2_with_key_sends_key_in_body_not_url() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_bls_payload())

    source = BlsMacroSource(api_key=SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)
    source.fetch_snapshot(RETRIEVED)
    assert "/v2/timeseries/data/" in str(seen[0].url)
    assert SECRET not in str(seen[0].url)
    assert SECRET.encode() in seen[0].content


def test_bls_missing_prior_year_fails_closed_per_indicator() -> None:
    payload = _bls_payload()
    results = payload["Results"]
    assert isinstance(results, dict)
    series_list = results["series"]
    assert isinstance(series_list, list)
    first = series_list[0]
    assert isinstance(first, dict)
    first["data"] = [{"year": "2026", "period": "M10", "periodName": "", "value": "330.000"}]
    source = BlsMacroSource(
        http_client=_client(lambda r: httpx.Response(200, json=payload)),
        sleep_fn=lambda _s: None,
    )
    snapshot = source.fetch_snapshot(RETRIEVED)
    assert {i.id for i in snapshot.indicators} == {"core_cpi_yoy", "unemployment_rate"}
    assert [u.id for u in snapshot.unavailable] == ["cpi_yoy"]


def _bea_rows(rows: list[tuple[str, str, str]], table: str = "T10101") -> dict[str, object]:
    """BEA GetData fixture shape (SeriesCode/CL_UNIT/UNIT_MULT carried)."""
    unit = "Percent change, annual rate" if table == "T10101" else "Index numbers"
    return {
        "BEAAPI": {
            "Results": {
                "Data": [
                    {
                        "TableName": table,
                        # A191RL is BEA's published GDP line code; the PCE code
                        # is a fixture label, not a claimed live SeriesCode.
                        "SeriesCode": "A191RL" if table == "T10101" else "PCE-FIXTURE",
                        "LineNumber": "1",
                        "LineDescription": description,
                        "TimePeriod": period,
                        "METRIC_NAME": "Fisher Quantity Index"
                        if table == "T10101"
                        else "Price Index",
                        "CL_UNIT": unit,
                        "UNIT_MULT": "0",
                        "DataValue": value,
                    }
                    for description, period, value in rows
                ]
            }
        }
    }


def test_bea_missing_key_unavailable_per_indicator() -> None:
    source = BeaMacroSource(api_key="", sleep_fn=lambda _s: None)
    snapshot = source.fetch_snapshot(RETRIEVED)
    assert snapshot.indicators == []
    assert [u.id for u in snapshot.unavailable] == [
        "real_gdp_growth",
        "pce_yoy",
        "core_pce_yoy",
    ]
    assert all(u.reason_code == "not_configured" for u in snapshot.unavailable)


def test_bea_parses_gdp_growth_and_derived_pce_yoy() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        table = request.url.params.get("TableName")
        if table == "T10101":
            return httpx.Response(
                200,
                json=_bea_rows(
                    [
                        ("Gross domestic product", "2026Q2", "2.1"),
                        ("Gross domestic product", "2026Q3", "2.8"),
                        ("Personal consumption expenditures", "2026Q3", "3.0"),
                    ]
                ),
            )
        return httpx.Response(
            200,
            json=_bea_rows(
                [
                    ("Personal consumption expenditures", "2025M10", "120.000"),
                    ("Personal consumption expenditures", "2026M10", "123.600"),
                    (
                        "Personal consumption expenditures excluding food and energy",
                        "2025M10",
                        "125.000",
                    ),
                    (
                        "Personal consumption expenditures excluding food and energy",
                        "2026M10",
                        "128.750",
                    ),
                ],
                table="T20804",
            ),
        )

    source = BeaMacroSource(api_key=SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {indicator.id: indicator for indicator in snapshot.indicators}
    assert by_id["real_gdp_growth"].value == "2.8"
    assert by_id["real_gdp_growth"].unit == "percent_annual_rate"
    assert by_id["real_gdp_growth"].period == "2026Q3"
    assert by_id["real_gdp_growth"].observed_on.isoformat() == "2026-09-30"
    assert by_id["real_gdp_growth"].derived is False
    assert by_id["pce_yoy"].value == "3.0"  # 123.6/120 - 1 = 3.00%
    assert by_id["pce_yoy"].derived is True
    assert by_id["core_pce_yoy"].value == "3.0"  # 128.75/125 - 1 = 3.00%
    assert snapshot.unavailable == []


def test_bea_error_payload_unavailable_without_key_leak() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"BEAAPI": {"Error": {"ErrorDetail": {"Description": SECRET}}}},
        )

    source = BeaMacroSource(api_key=SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)
    snapshot = source.fetch_snapshot(RETRIEVED)
    assert snapshot.indicators == []
    assert len(snapshot.unavailable) == 3
    assert all(SECRET not in u.reason_code for u in snapshot.unavailable)


class _StubSource:
    def __init__(
        self,
        name: str,
        ids: tuple[str, ...],
        snapshot: MacroSnapshot | None = None,
        fail: bool = False,
    ) -> None:
        self._name = name
        self._ids = ids
        self._snapshot = snapshot
        self._fail = fail
        self.calls = 0

    @property
    def source_name(self) -> str:
        return self._name

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        return self._ids

    @property
    def market_code(self) -> str:
        return "US"

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        del retrieved_at
        self.calls += 1
        if self._fail:
            raise RuntimeError("source down")
        return self._snapshot or MacroSnapshot()


def test_macro_service_one_source_down_others_still_served_and_cached() -> None:
    treasury = TreasuryMacroSource(
        yield_curve_url="https://home.treasury.gov/yield?month={month}",
        http_client=_client(lambda r: httpx.Response(200, content=TREASURY_XML)),
        sleep_fn=lambda _s: None,
    )
    down = _StubSource("BLS", ("cpi_yoy", "core_cpi_yoy", "unemployment_rate"), fail=True)
    bea = BeaMacroSource(api_key="", sleep_fn=lambda _s: None)
    clock = {"now": 0.0}
    service = MacroService(
        [treasury, down, bea],
        cache_ttl_seconds=3600,
        clock_fn=lambda: clock["now"],
        now_fn=lambda: RETRIEVED,
    )
    snapshot = service.get_snapshot()
    assert [i.id for i in snapshot.indicators] == [
        "treasury_2y",
        "treasury_10y",
        "treasury_10y_2y_spread",
    ]
    unavailable_ids = [u.id for u in snapshot.unavailable]
    assert unavailable_ids == [
        "cpi_yoy",
        "core_cpi_yoy",
        "unemployment_rate",
        "real_gdp_growth",
        "pce_yoy",
        "core_pce_yoy",
    ]
    # Every canonical id appears exactly once across both lists.
    all_ids = [i.id for i in snapshot.indicators] + unavailable_ids
    assert sorted(all_ids) == sorted(MACRO_INDICATOR_IDS)

    # Cached within TTL: the down source is not retried.
    assert service.get_snapshot() is snapshot
    assert down.calls == 1
    clock["now"] = 3601.0
    service.get_snapshot()
    assert down.calls == 2


def test_treasury_handles_gzip_encoded_response() -> None:
    compressed = gzip.compress(TREASURY_XML)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={
                "Content-Encoding": "gzip",
                "Content-Length": str(len(compressed)),
            },
            content=compressed,
        )

    source = TreasuryMacroSource(
        yield_curve_url="https://home.treasury.gov/yield?month={month}",
        http_client=_client(handler),
        sleep_fn=lambda _s: None,
    )
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {indicator.id: indicator for indicator in snapshot.indicators}
    assert by_id["treasury_2y"].value == "4.74"
    assert by_id["treasury_10y"].value == "4.88"


def test_bea_parses_live_t20804_pce_descriptions() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        table = request.url.params.get("TableName")
        if table == "T10101":
            return httpx.Response(
                200, json=_bea_rows([("Gross domestic product", "2026Q3", "4.3")])
            )
        return httpx.Response(
            200,
            json=_bea_rows(
                [
                    ("Personal consumption expenditures (PCE)", "2025M10", "120.000"),
                    ("Personal consumption expenditures (PCE)", "2026M10", "123.600"),
                    ("PCE excluding food and energy", "2025M10", "125.000"),
                    ("PCE excluding food and energy", "2026M10", "128.750"),
                ],
                table="T20804",
            ),
        )

    source = BeaMacroSource(api_key=SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)
    snapshot = source.fetch_snapshot(RETRIEVED)
    by_id = {indicator.id: indicator for indicator in snapshot.indicators}
    assert by_id["real_gdp_growth"].value == "4.3"
    assert by_id["pce_yoy"].value == "3.0"
    assert by_id["core_pce_yoy"].value == "3.0"
    assert snapshot.unavailable == []


@pytest.mark.parametrize(
    ("status", "reason"),
    [(401, "authentication_failed"), (403, "authentication_failed"), (429, "rate_limited")],
)
def test_bea_http_failure_class_reaches_all_indicators(status: int, reason: str) -> None:
    """AUD-013: auth/rate-limit class survives for PCE too, not just GDP.

    The body is deliberately non-JSON: the HTTP status class must win
    over payload parsing, and no key material may appear in the result.
    """
    seen_tables: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_tables.append(str(request.url.params.get("TableName")))
        return httpx.Response(status, content=b"not json")

    source = BeaMacroSource(
        api_key=SECRET,
        http_client=_client(handler),
        max_retries=0,
        sleep_fn=lambda _s: None,
    )
    snapshot = source.fetch_snapshot(RETRIEVED)
    assert snapshot.indicators == []
    assert {u.id: u.reason_code for u in snapshot.unavailable} == {
        "real_gdp_growth": reason,
        "pce_yoy": reason,
        "core_pce_yoy": reason,
    }
    assert set(seen_tables) == {"T10101", "T20804"}
    assert all(SECRET not in u.reason_code for u in snapshot.unavailable)


def test_bea_daily_quota_exhaustion_is_quota_exhausted_for_all_indicators() -> None:
    """AUD-013: the self-imposed daily quota guard reports quota_exhausted.

    Quota of 1 lets the shared T20804 call through; T10101 then hits the
    guard. A second fetch hits it on T20804 first, and both PCE
    indicators must keep the quota class (not a generic transient).
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_bea_rows(
                [
                    ("Personal consumption expenditures (PCE)", "2025M10", "120.000"),
                    ("Personal consumption expenditures (PCE)", "2026M10", "123.600"),
                    ("PCE excluding food and energy", "2025M10", "125.000"),
                    ("PCE excluding food and energy", "2026M10", "128.750"),
                ],
                table="T20804",
            ),
        )

    source = BeaMacroSource(
        api_key=SECRET,
        http_client=_client(handler),
        max_retries=0,
        daily_call_quota=1,
        sleep_fn=lambda _s: None,
    )
    first = source.fetch_snapshot(RETRIEVED)
    assert {i.id for i in first.indicators} == {"pce_yoy", "core_pce_yoy"}
    assert {u.id: u.reason_code for u in first.unavailable} == {
        "real_gdp_growth": "quota_exhausted"
    }
    second = source.fetch_snapshot(RETRIEVED)
    assert second.indicators == []
    assert {u.reason_code for u in second.unavailable} == {"quota_exhausted"}
    assert len(second.unavailable) == 3


def _bea_source(handler: Callable[[httpx.Request], httpx.Response]) -> BeaMacroSource:
    return BeaMacroSource(api_key=SECRET, http_client=_client(handler), sleep_fn=lambda _s: None)


def _bea_ok_handler(calls: list[str]) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        table = str(request.url.params.get("TableName"))
        calls.append(table)
        if table == "T10101":
            return httpx.Response(
                200, json=_bea_rows([("Gross domestic product", "2026Q3", "-1,234.5")])
            )
        return httpx.Response(
            200,
            json=_bea_rows(
                [
                    ("Personal consumption expenditures (PCE)", "2025M10", "120.000"),
                    ("Personal consumption expenditures (PCE)", "2026M10", "123.600"),
                    ("PCE excluding food and energy", "2025M10", "125.000"),
                    ("PCE excluding food and energy", "2026M10", "128.750"),
                ],
                table="T20804",
            ),
        )

    return handler


def test_bea_comma_and_negative_values_parse() -> None:
    calls: list[str] = []
    snapshot = _bea_source(_bea_ok_handler(calls)).fetch_snapshot(RETRIEVED)
    by_id = {indicator.id: indicator for indicator in snapshot.indicators}
    # Thousands separators are stripped; the sign is preserved exactly.
    assert by_id["real_gdp_growth"].value == "-1234.5"
    assert sorted(calls) == ["T10101", "T20804"]


@pytest.mark.parametrize("marker", ["(NA)", "(D)", "(NM)", "(L)", "(S)", "---", "...", ""])
def test_bea_missing_markers_are_unavailable_never_zero(marker: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("TableName") == "T10101":
            return httpx.Response(
                200, json=_bea_rows([("Gross domestic product", "2026Q3", marker)])
            )
        return httpx.Response(200, json=_bea_rows([], table="T20804"))

    snapshot = _bea_source(handler).fetch_snapshot(RETRIEVED)
    assert snapshot.indicators == []
    assert {u.id: u.reason_code for u in snapshot.unavailable} == {
        "real_gdp_growth": "insufficient_data",
        "pce_yoy": "insufficient_data",
        "core_pce_yoy": "insufficient_data",
    }


def test_bea_wrong_table_unit_or_scale_rows_rejected() -> None:
    """Same description, wrong table/unit/scale: never read as the figure."""

    def payload(table: str, unit: str, mult: str) -> dict[str, object]:
        return {
            "BEAAPI": {
                "Results": {
                    "Data": [
                        {
                            "TableName": table,
                            "SeriesCode": "A191RL",
                            "LineDescription": "Gross domestic product",
                            "TimePeriod": "2026Q3",
                            "CL_UNIT": unit,
                            "UNIT_MULT": mult,
                            "DataValue": "9.9",
                        }
                    ]
                }
            }
        }

    for table, unit, mult in (
        ("T10105", "Percent change, annual rate", "0"),  # level table, not T10101
        ("T10101", "Billions of chained dollars", "0"),  # level unit, not percent
        ("T10101", "Percent change, annual rate", "6"),  # scaled, not unscaled
    ):

        def handler(
            request: httpx.Request,
            table: str = table,
            unit: str = unit,
            mult: str = mult,
        ) -> httpx.Response:
            if request.url.params.get("TableName") == "T10101":
                return httpx.Response(200, json=payload(table, unit, mult))
            return httpx.Response(200, json=_bea_rows([], table="T20804"))

        snapshot = _bea_source(handler).fetch_snapshot(RETRIEVED)
        assert snapshot.indicators == [], (table, unit, mult)
        assert {u.id for u in snapshot.unavailable} == {
            "real_gdp_growth",
            "pce_yoy",
            "core_pce_yoy",
        }


def test_bea_conflicting_duplicate_and_future_period_fail_closed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("TableName") == "T10101":
            return httpx.Response(
                200,
                json=_bea_rows(
                    [
                        ("Gross domestic product", "2026Q3", "2.8"),
                        ("Gross domestic product", "2026Q3", "3.1"),  # conflict
                        ("Gross domestic product", "2027Q1", "9.9"),  # future
                    ]
                ),
            )
        return httpx.Response(
            200,
            json=_bea_rows(
                [
                    ("Personal consumption expenditures (PCE)", "2025M13", "120.000"),
                    ("Personal consumption expenditures (PCE)", "2026M10", "123.600"),
                ],
                table="T20804",
            ),
        )

    snapshot = _bea_source(handler).fetch_snapshot(RETRIEVED)
    assert snapshot.indicators == []
    reasons = {u.id: u.reason_code for u in snapshot.unavailable}
    assert reasons["real_gdp_growth"] == "duplicate_series"
    # Invalid month 13 rejected, so no prior-year PCE level: insufficient.
    assert reasons["pce_yoy"] == "insufficient_data"


def test_bea_cache_expiry_and_failure_fallback_via_macro_service() -> None:
    """Per-source cache: BEA success cached; BEA failure never kills others."""
    calls: list[str] = []
    clock = {"now": 0.0}
    service = MacroService(
        [_bea_source(_bea_ok_handler(calls))],
        cache_ttl_seconds=3600,
        negative_cache_ttl_seconds=60,
        clock_fn=lambda: clock["now"],
        now_fn=lambda: RETRIEVED,
    )
    first = service.get_snapshot()
    assert {i.id for i in first.indicators} == {
        "real_gdp_growth",
        "pce_yoy",
        "core_pce_yoy",
    }
    assert len(calls) == 2
    # Within TTL: served from cache, BEA not refetched (quota protected).
    assert service.get_snapshot() is first
    assert len(calls) == 2
    # After expiry: exactly one refetch round.
    clock["now"] = 3601.0
    service.get_snapshot()
    assert len(calls) == 4

    # Failure fallback: BEA 500s, a healthy stub source still serves and
    # BEA indicators are honestly unavailable; retry only after the
    # short negative TTL, not on every request.
    bea_calls: list[str] = []

    def down(request: httpx.Request) -> httpx.Response:
        bea_calls.append(str(request.url.params.get("TableName")))
        return httpx.Response(500, content=b"down")

    clock2 = {"now": 0.0}
    service2 = MacroService(
        [
            _StubSource("Treasury", ("treasury_2y",)),
            BeaMacroSource(
                api_key=SECRET,
                http_client=_client(down),
                max_retries=0,
                sleep_fn=lambda _s: None,
            ),
        ],
        cache_ttl_seconds=3600,
        negative_cache_ttl_seconds=60,
        clock_fn=lambda: clock2["now"],
        now_fn=lambda: RETRIEVED,
    )
    snapshot = service2.get_snapshot()
    bea_unavailable = [u for u in snapshot.unavailable if u.source == "BEA"]
    assert {u.id for u in bea_unavailable} == {
        "real_gdp_growth",
        "pce_yoy",
        "core_pce_yoy",
    }
    assert all(u.reason_code == "source_unavailable" for u in bea_unavailable)
    calls_after_first = len(bea_calls)
    assert calls_after_first == 2
    service2.get_snapshot()
    assert len(bea_calls) == calls_after_first  # negative-cached
    clock2["now"] = 61.0
    service2.get_snapshot()
    assert len(bea_calls) == calls_after_first + 2  # retried after TTL
