"""BLS Public Data API macro adapter (CPI, core CPI, unemployment).

No key needed on the v1 route (25 queries/day); with a free BLS_API_KEY the
v2 route is used (500/day) and the key travels in the POST body, never the
URL. CPI year-on-year changes are derived here from the published unadjusted
index levels (CUUR0000SA0 / CUUR0000SA0L1E) and labelled derived; the
unemployment rate (LNS14000000, seasonally adjusted) is published directly.
BLS material is public domain — cite BLS and the retrieval date, with the
BLS disclaimer, and never use the BLS logo (see adapters/README.md).
"""

import calendar
import time
from collections.abc import Callable, Mapping
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

import httpx

from app.contracts.macro import MacroIndicator, MacroSnapshot, MacroUnavailable
from app.modules.m1_acquisition.adapters.payload_parsing import (
    as_dict,
    as_list,
    format_decimal,
    parse_decimal,
    parse_json_object,
    require_ok_status,
)
from app.modules.m1_acquisition.adapters.provider_http import ProviderHttpClient
from app.modules.m1_acquisition.domain.errors import ProviderFetchError
from app.modules.m1_acquisition.domain.macro_port import BLS_INDICATOR_IDS

SOURCE_NAME = "BLS"
_PROVIDER = "bls"

# Canonical indicator id -> config key in config/providers.yaml macro.bls.series
_SERIES_KEYS: dict[str, str] = {
    "cpi_yoy": "cpi",
    "core_cpi_yoy": "core_cpi",
    "unemployment_rate": "unemployment_rate",
}
_DEFAULT_SERIES: dict[str, str] = {
    "cpi": "CUUR0000SA0",
    "core_cpi": "CUUR0000SA0L1E",
    "unemployment_rate": "LNS14000000",
}


def _month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


class BlsMacroSource:
    """BLS CPI/core CPI YoY (derived) + unemployment behind MacroDataSource."""

    def __init__(
        self,
        *,
        base_url: str = "https://api.bls.gov/publicAPI",
        api_key: str = "",
        series: Mapping[str, str] | None = None,
        timeout_seconds: float = 10.0,
        max_retries: int = 1,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key.strip()
        merged = dict(_DEFAULT_SERIES)
        if series:
            merged.update({key: value for key, value in series.items() if value})
        self._series = merged
        self._http = ProviderHttpClient(
            _PROVIDER,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            http_client=http_client,
            sleep_fn=sleep_fn,
            clock_fn=clock_fn,
        )

    @property
    def source_name(self) -> str:
        """Publishing agency name shown to users."""
        return SOURCE_NAME

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        """Canonical ids owned by this source."""
        return BLS_INDICATOR_IDS

    def close(self) -> None:
        """Close the underlying HTTP client if owned."""
        self._http.close()

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        """Fetch all three series in one POST; fail per-indicator."""
        series_ids = [
            self._series[_SERIES_KEYS[indicator_id]] for indicator_id in BLS_INDICATOR_IDS
        ]
        version = "v2" if self._api_key else "v1"
        body: dict[str, object] = {
            "seriesid": series_ids,
            "startyear": str(retrieved_at.year - 2),
            "endyear": str(retrieved_at.year),
        }
        if self._api_key:
            body["registrationkey"] = self._api_key
        response = self._http.post_json(f"{self._base_url}/{version}/timeseries/data/", body)
        payload = parse_json_object(_PROVIDER, response)
        require_ok_status(_PROVIDER, response)
        if payload.get("status") != "REQUEST_SUCCEEDED":
            raise ProviderFetchError(_PROVIDER, "provider returned an error status")

        observations = self._parse_observations(payload)
        indicators: list[MacroIndicator] = []
        unavailable: list[MacroUnavailable] = []
        for indicator_id in BLS_INDICATOR_IDS:
            series_id = self._series[_SERIES_KEYS[indicator_id]]
            monthly = observations.get(series_id, {})
            indicator = self._build_indicator(indicator_id, monthly, retrieved_at)
            if indicator is None:
                unavailable.append(
                    MacroUnavailable(
                        id=indicator_id,
                        source=SOURCE_NAME,
                        reason=f"BLS series {series_id} did not return enough data.",
                    )
                )
            else:
                indicators.append(indicator)
        return MacroSnapshot(indicators=indicators, unavailable=unavailable)

    @staticmethod
    def _parse_observations(
        payload: dict[str, object],
    ) -> dict[str, dict[tuple[int, int], Decimal]]:
        """Map series id -> {(year, month): value}; skips gaps like '-'."""
        results = as_dict(payload.get("Results")) or {}
        series_list = as_list(results.get("series")) or []
        observations: dict[str, dict[tuple[int, int], Decimal]] = {}
        for raw_series in series_list:
            series = as_dict(raw_series)
            if series is None:
                continue
            series_id = series.get("seriesID")
            if not isinstance(series_id, str):
                continue
            monthly: dict[tuple[int, int], Decimal] = {}
            for raw_point in as_list(series.get("data")) or []:
                point = as_dict(raw_point)
                if point is None:
                    continue
                year_raw, period_raw, value_raw = (
                    point.get("year"),
                    point.get("period"),
                    point.get("value"),
                )
                if not isinstance(period_raw, str) or not period_raw.startswith("M"):
                    continue
                try:
                    year = int(str(year_raw))
                    month = int(period_raw[1:])
                except ValueError:
                    continue
                if not 1 <= month <= 12:  # M13 is the annual average
                    continue
                if isinstance(value_raw, str) and value_raw.strip() in ("", "-"):
                    continue  # published gap (e.g. funding-lapse months)
                try:
                    monthly[(year, month)] = parse_decimal(_PROVIDER, value_raw, "value")
                except ProviderFetchError:
                    continue
            observations[series_id] = monthly
        return observations

    @staticmethod
    def _build_indicator(
        indicator_id: str,
        monthly: dict[tuple[int, int], Decimal],
        retrieved_at: datetime,
    ) -> MacroIndicator | None:
        """Latest unemployment rate, or CPI YoY derived from index levels."""
        if not monthly:
            return None
        year, month = max(monthly)
        latest = monthly[(year, month)]
        if indicator_id == "unemployment_rate":
            value, derived = latest, False
        else:
            prior = monthly.get((year - 1, month))
            if prior is None or prior == 0:
                return None
            value = ((latest / prior) - 1) * 100
            value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            derived = True
        return MacroIndicator(
            id=indicator_id,
            source=SOURCE_NAME,
            value=format_decimal(value),
            unit="percent",
            period=f"{year:04d}-{month:02d}",
            observed_on=_month_end(year, month),
            retrieved_at=retrieved_at,
            derived=derived,
        )
