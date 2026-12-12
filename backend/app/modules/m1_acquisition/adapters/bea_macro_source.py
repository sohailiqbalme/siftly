"""BEA API macro adapter (real GDP growth, PCE and core PCE inflation).

Needs a free 36-character BEA UserID (BEA_API_KEY); without it every BEA
indicator is honestly unavailable. The UserID travels as the ``UserID``
query parameter because that is BEA's documented design;
ProviderHttpClient guarantees it never appears in errors or logs.

Tables (NIPA): T10101 "Percent Change From Preceding Period in Real Gross
Domestic Product" (quarterly, annual rate) and T20804 "Price Indexes for
Personal Consumption Expenditures by Major Type of Product" (monthly index
levels; YoY derived here). Rows are matched by LineDescription text rather
than hard-coded line numbers, and a description that is not found fails
closed per-indicator. UNVERIFIED against a live key (none exists yet):
table ids come from the research brief's secondary sources — verify with
GetParameterValues once Sohail registers (see adapters/README.md).
Attribution: display the BEA API notice; no implied endorsement.
"""

import calendar
import re
import time
from collections.abc import Callable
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
from app.modules.m1_acquisition.domain.macro_port import BEA_INDICATOR_IDS

SOURCE_NAME = "BEA"
_PROVIDER = "bea"
_GDP_TABLE = "T10101"
_PCE_TABLE = "T20804"
_QUARTER_RE = re.compile(r"^(\d{4})Q([1-4])$")
_MONTH_RE = re.compile(r"^(\d{4})M(\d{1,2})$")


def _normalize_description(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.strip().lower().split())


class BeaMacroSource:
    """BEA GDP/PCE indicators behind the MacroDataSource port."""

    def __init__(
        self,
        *,
        base_url: str = "https://apps.bea.gov/api/data",
        api_key: str = "",
        timeout_seconds: float = 10.0,
        max_retries: int = 1,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key.strip()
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
        return BEA_INDICATOR_IDS

    def close(self) -> None:
        """Close the underlying HTTP client if owned."""
        self._http.close()

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        """GDP growth + PCE/core PCE YoY; per-indicator fail-closed."""
        if not self._api_key:
            return MacroSnapshot(
                indicators=[],
                unavailable=[
                    MacroUnavailable(
                        id=indicator_id,
                        source=SOURCE_NAME,
                        reason="BEA_API_KEY is not configured (free BEA UserID required).",
                    )
                    for indicator_id in BEA_INDICATOR_IDS
                ],
            )
        # PCE and core PCE share one T20804 call; GDP is independent, so a
        # failure in one table never takes down the other table's indicators.
        try:
            pce_rows: list[dict[str, object]] | None = self._fetch_table_rows(
                _PCE_TABLE,
                "M",
                [retrieved_at.year - 2, retrieved_at.year - 1, retrieved_at.year],
            )
        except ProviderFetchError:
            pce_rows = None
        indicators: list[MacroIndicator] = []
        unavailable: list[MacroUnavailable] = []
        for indicator_id, fetch in (
            ("real_gdp_growth", self._fetch_gdp_growth),
            ("pce_yoy", lambda at: self._pce_yoy_indicator("pce_yoy", pce_rows, at)),
            ("core_pce_yoy", lambda at: self._pce_yoy_indicator("core_pce_yoy", pce_rows, at)),
        ):
            try:
                indicator = fetch(retrieved_at)
            except ProviderFetchError:
                indicator = None
            if indicator is None:
                unavailable.append(
                    MacroUnavailable(
                        id=indicator_id,
                        source=SOURCE_NAME,
                        reason="BEA data could not be retrieved for this indicator.",
                    )
                )
            else:
                indicators.append(indicator)
        return MacroSnapshot(indicators=indicators, unavailable=unavailable)

    def _fetch_table_rows(
        self, table_name: str, frequency: str, years: list[int]
    ) -> list[dict[str, object]]:
        """One NIPA GetData call; returns Data rows or raises ProviderFetchError."""
        response = self._http.get(
            self._base_url,
            params={
                "UserID": self._api_key,
                "method": "GetData",
                "DatasetName": "NIPA",
                "TableName": table_name,
                "Frequency": frequency,
                "Year": ",".join(str(year) for year in years),
                "ResultFormat": "JSON",
            },
        )
        payload = parse_json_object(_PROVIDER, response)
        require_ok_status(_PROVIDER, response)
        bea_api = as_dict(payload.get("BEAAPI")) or {}
        if "Error" in bea_api:
            raise ProviderFetchError(_PROVIDER, "provider returned an error")
        results = as_dict(bea_api.get("Results")) or {}
        if "Error" in results:
            raise ProviderFetchError(_PROVIDER, "provider returned an error")
        rows: list[dict[str, object]] = []
        for raw in as_list(results.get("Data")) or []:
            row = as_dict(raw)
            if row is not None:
                rows.append(row)
        return rows

    @staticmethod
    def _row_value(row: dict[str, object]) -> Decimal | None:
        raw = row.get("DataValue")
        if isinstance(raw, str) and raw.strip() in ("", "--", "(NA)", "NA"):
            return None
        try:
            return parse_decimal(_PROVIDER, raw, "DataValue")
        except ProviderFetchError:
            return None

    def _fetch_gdp_growth(self, retrieved_at: datetime) -> MacroIndicator | None:
        rows = self._fetch_table_rows(_GDP_TABLE, "Q", [retrieved_at.year - 1, retrieved_at.year])
        best: tuple[tuple[int, int], Decimal] | None = None
        for row in rows:
            if _normalize_description(row.get("LineDescription")) != "gross domestic product":
                continue
            match = _QUARTER_RE.match(str(row.get("TimePeriod", "")).strip())
            value = self._row_value(row)
            if match is None or value is None:
                continue
            key = (int(match.group(1)), int(match.group(2)))
            if best is None or key > best[0]:
                best = (key, value)
        if best is None:
            return None
        (year, quarter), value = best
        month = quarter * 3
        return MacroIndicator(
            id="real_gdp_growth",
            source=SOURCE_NAME,
            value=format_decimal(value),
            unit="percent_annual_rate",
            period=f"{year:04d}Q{quarter}",
            observed_on=date(year, month, calendar.monthrange(year, month)[1]),
            retrieved_at=retrieved_at,
            derived=False,
        )

    def _pce_yoy_indicator(
        self,
        indicator_id: str,
        rows: list[dict[str, object]] | None,
        retrieved_at: datetime,
    ) -> MacroIndicator | None:
        if rows is None:
            return None
        monthly: dict[tuple[int, int], Decimal] = {}
        for row in rows:
            description = _normalize_description(row.get("LineDescription"))
            if indicator_id == "core_pce_yoy":
                matches = "excluding food and energy" in description and (
                    "personal consumption expenditures" in description
                )
            else:
                matches = description == "personal consumption expenditures"
            if not matches:
                continue
            match = _MONTH_RE.match(str(row.get("TimePeriod", "")).strip())
            value = self._row_value(row)
            if match is None or value is None:
                continue
            monthly[(int(match.group(1)), int(match.group(2)))] = value
        if not monthly:
            return None
        year, month = max(monthly)
        prior = monthly.get((year - 1, month))
        if prior is None or prior == 0:
            return None
        value = (((monthly[(year, month)] / prior) - 1) * 100).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return MacroIndicator(
            id=indicator_id,
            source=SOURCE_NAME,
            value=format_decimal(value),
            unit="percent",
            period=f"{year:04d}-{month:02d}",
            observed_on=date(year, month, calendar.monthrange(year, month)[1]),
            retrieved_at=retrieved_at,
            derived=True,
        )
