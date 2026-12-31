"""BEA API macro adapter (real GDP growth, PCE and core PCE inflation).

Needs a free 36-character BEA UserID (env key); without it every BEA
indicator is honestly unavailable with reason_code ``not_configured``. The
UserID travels as the ``UserID`` query parameter because that is BEA's
documented design; ProviderHttpClient guarantees it never appears in
errors or logs.

Tables (NIPA): T10101 "Percent Change From Preceding Period in Real Gross
Domestic Product" (quarterly, annual rate) and T20804 "Price Indexes for
Personal Consumption Expenditures by Major Type of Product" (monthly index
levels; YoY derived here). Rows are matched by exact normalized
LineDescription (never substring) plus exact SeriesCode consistency when
the payload carries one; duplicate rows for one period with conflicting
values fail that indicator closed (``duplicate_series``). A row whose
``TableName`` names a different table, whose ``CL_UNIT`` is not the
expected unit kind (percent change for GDP, an index for PCE), or whose
``UNIT_MULT`` is non-zero is rejected rather than rescaled by guesswork —
BEA publishes ``DataValue`` with thousands separators and missing-value
markers such as ``(NA)``/``(D)``/``(NM)``, which read as unavailable,
never as zero. Periods are validated (month 1-12, quarter 1-4, sane
year, never in the future) and one bad series never kills the other
indicators. Fixture-verified only: UNVERIFIED against a live key (none
exists yet) — verify table ids, line descriptions and units with
GetParameterValues once Sohail registers (see adapters/README.md).
Attribution: display the BEA API notice; no implied endorsement.
"""

import calendar
import re
import time
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal

import httpx

from app.contracts.macro import MacroIndicator, MacroSnapshot, MacroUnavailable
from app.core.decimal_precision import ROUNDING_MODE
from app.core.security_guards import validate_outbound_url
from app.modules.m1_acquisition.adapters.payload_parsing import (
    as_dict,
    as_list,
    format_decimal,
    parse_decimal,
    parse_json_object,
    require_ok_status,
)
from app.modules.m1_acquisition.adapters.provider_http import (
    DEFAULT_MAX_RESPONSE_BYTES,
    ProviderHttpClient,
)
from app.modules.m1_acquisition.domain.errors import ProviderFetchError
from app.modules.m1_acquisition.domain.macro_port import BEA_INDICATOR_IDS

SOURCE_NAME = "BEA"
_PROVIDER = "bea"
_ALLOWED_HOSTS = frozenset({"apps.bea.gov"})  # SSRF pin (P10-009)
_GDP_TABLE = "T10101"
_PCE_TABLE = "T20804"
_QUARTER_RE = re.compile(r"^(\d{4})Q([1-4])$")
_MONTH_RE = re.compile(r"^(\d{4})M(\d{1,2})$")
_MIN_YEAR = 1900

# Exact normalized LineDescription per indicator (substring matches are how
# a neighbouring series silently becomes the wrong figure). BEA's live
# T20804 table uses "Personal consumption expenditures (PCE)" and
# "PCE excluding food and energy".
_EXACT_DESCRIPTIONS: dict[str, frozenset[str]] = {
    "real_gdp_growth": frozenset({"gross domestic product"}),
    "pce_yoy": frozenset(
        {"personal consumption expenditures (pce)", "personal consumption expenditures"}
    ),
    "core_pce_yoy": frozenset(
        {
            "pce excluding food and energy",
            "personal consumption expenditures excluding food and energy",
        }
    ),
}


def _normalize_description(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.strip().lower().split())


class _DuplicateSeriesError(Exception):
    """Conflicting duplicate rows for one indicator period."""


class BeaMacroSource:
    """BEA GDP/PCE indicators behind the MacroDataSource port (US market)."""

    def __init__(
        self,
        *,
        base_url: str = "https://apps.bea.gov/api/data",
        api_key: str = "",
        timeout_seconds: float = 10.0,
        max_retries: int = 1,
        max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
        daily_call_quota: int | None = None,
        gdp_table: str = _GDP_TABLE,
        pce_table: str = _PCE_TABLE,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._base_url = validate_outbound_url(base_url, allowed_hosts=_ALLOWED_HOSTS).rstrip("/")
        # Table ids come from config/providers.yaml (macro.bea); the
        # defaults are the fixture-verified ids, still unverified live.
        self._gdp_table = gdp_table.strip() or _GDP_TABLE
        self._pce_table = pce_table.strip() or _PCE_TABLE
        self._api_key = api_key
        self._http = ProviderHttpClient(
            _PROVIDER,
            allowed_hosts=_ALLOWED_HOSTS,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            max_response_bytes=max_response_bytes,
            daily_call_quota=daily_call_quota,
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

    @property
    def market_code(self) -> str:
        """BEA series describe the United States market."""
        return "US"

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
                        reason_code="not_configured",
                    )
                    for indicator_id in BEA_INDICATOR_IDS
                ],
                retrieved_at=retrieved_at,
            )
        # PCE and core PCE share one T20804 call; GDP is independent, so a
        # failure in one table never takes down the other table's indicators.
        pce_error: ProviderFetchError | None = None
        try:
            pce_rows: list[dict[str, object]] | None = self._fetch_table_rows(
                self._pce_table,
                "M",
                [retrieved_at.year - 2, retrieved_at.year - 1, retrieved_at.year],
            )
        except ProviderFetchError as exc:
            # Preserve the failure class (auth/rate-limit/quota) for both
            # PCE indicators: flattening it to a generic transient error
            # would cache an auth/quota state on the short negative TTL
            # and show the wrong reason label (AUD-013).
            pce_rows = None
            pce_error = exc
        except Exception:
            pce_rows = None
        indicators: list[MacroIndicator] = []
        unavailable: list[MacroUnavailable] = []
        builders: tuple[tuple[str, Callable[[datetime], MacroIndicator | None]], ...] = (
            ("real_gdp_growth", self._fetch_gdp_growth),
            ("pce_yoy", lambda at: self._pce_yoy_indicator("pce_yoy", pce_rows, at, pce_error)),
            (
                "core_pce_yoy",
                lambda at: self._pce_yoy_indicator("core_pce_yoy", pce_rows, at, pce_error),
            ),
        )
        for indicator_id, fetch in builders:
            indicator: MacroIndicator | None = None
            reason_code = "source_unavailable"
            try:
                indicator = fetch(retrieved_at)
                if indicator is None:
                    reason_code = "insufficient_data"
            except _DuplicateSeriesError:
                reason_code = "duplicate_series"
            except ProviderFetchError as exc:
                indicator = None
                reason_code = {
                    "rate_limited": "rate_limited",
                    "authentication_failed": "authentication_failed",
                    "quota_exhausted": "quota_exhausted",
                    "not_found": "insufficient_data",
                    "invalid_response": "invalid_observation",
                    "oversized_response": "invalid_observation",
                }.get(exc.kind, "source_unavailable")
            except Exception:  # one bad series never kills the source
                indicator = None
            if indicator is None:
                unavailable.append(
                    MacroUnavailable(
                        id=indicator_id,
                        source=SOURCE_NAME,
                        reason_code=reason_code,
                    )
                )
            else:
                indicators.append(indicator)
        return MacroSnapshot(
            indicators=indicators, unavailable=unavailable, retrieved_at=retrieved_at
        )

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
        require_ok_status(_PROVIDER, response)
        payload = parse_json_object(_PROVIDER, response)
        bea_api = as_dict(payload.get("BEAAPI")) or {}
        if "Error" in bea_api:
            raise ProviderFetchError(_PROVIDER, "provider returned an error")
        results = as_dict(bea_api.get("Results")) or {}
        if "Error" in results:
            raise ProviderFetchError(_PROVIDER, "provider returned an error")
        rows: list[dict[str, object]] = []
        for raw in as_list(results.get("Data")) or []:
            row = as_dict(raw)
            if row is None:
                continue
            # A row naming a different table is not evidence for this
            # table's indicators, whatever its description says.
            row_table = row.get("TableName")
            if (
                isinstance(row_table, str)
                and row_table.strip()
                and row_table.strip().upper() != table_name.strip().upper()
            ):
                continue
            rows.append(row)
        return rows

    # BEA missing-value markers: not available / suppressed / not
    # meaningful / less than half the unit shown / not applicable.
    _MISSING_MARKERS = frozenset(
        {"", "--", "---", "...", "(NA)", "NA", "(D)", "(NM)", "(L)", "(S)"}
    )

    @staticmethod
    def _row_value(row: dict[str, object]) -> Decimal | None:
        raw = row.get("DataValue")
        if isinstance(raw, str) and raw.strip().upper() in BeaMacroSource._MISSING_MARKERS:
            return None
        try:
            return parse_decimal(_PROVIDER, raw, "DataValue")
        except ProviderFetchError:
            return None

    @staticmethod
    def _row_unit_ok(row: dict[str, object], indicator_id: str) -> bool:
        """CL_UNIT/UNIT_MULT must match the indicator, when carried.

        GDP growth is a percent change at an annual rate; PCE is an
        index level. A level in dollars or a percent change under the
        same description must never be read as the other. UNIT_MULT is
        BEA's base-10 scale exponent: these indicators are unscaled, so
        a non-zero multiplier is rejected instead of applied by guess.
        Absent fields stay acceptable (older fixture shape); present
        fields must agree.
        """
        unit_mult = row.get("UNIT_MULT")
        if unit_mult is not None and str(unit_mult).strip() not in ("", "0"):
            return False
        cl_unit = row.get("CL_UNIT")
        if not isinstance(cl_unit, str) or not cl_unit.strip():
            return True
        unit = " ".join(cl_unit.strip().lower().split())
        if indicator_id == "real_gdp_growth":
            return "percent change" in unit
        return "index" in unit

    @staticmethod
    def _series_values(
        rows: list[dict[str, object]],
        indicator_id: str,
        period_pattern: re.Pattern[str],
        retrieved_at: datetime,
        *,
        monthly: bool,
    ) -> dict[tuple[int, int], Decimal]:
        """Exact-description series values by (year, sub-period), validated.

        Rows with an invalid month (00, 13-99), an insane/future year, or a
        future period are rejected; conflicting duplicates (including two
        different SeriesCodes claiming the same exact description) raise
        _DuplicateSeriesError so the indicator fails closed.
        """
        exact = _EXACT_DESCRIPTIONS[indicator_id]
        values: dict[tuple[int, int], Decimal] = {}
        series_codes: set[str] = set()
        for row in rows:
            if _normalize_description(row.get("LineDescription")) not in exact:
                continue
            if not BeaMacroSource._row_unit_ok(row, indicator_id):
                continue
            match = period_pattern.match(str(row.get("TimePeriod", "")).strip())
            value = BeaMacroSource._row_value(row)
            if match is None or value is None:
                continue
            year, sub_period = int(match.group(1)), int(match.group(2))
            if monthly and not 1 <= sub_period <= 12:
                continue
            if not monthly and not 1 <= sub_period <= 4:
                continue
            if not _MIN_YEAR <= year <= retrieved_at.year:
                continue
            period_end_month = sub_period if monthly else sub_period * 3
            period_end = date(
                year, period_end_month, calendar.monthrange(year, period_end_month)[1]
            )
            if period_end > retrieved_at.date():
                continue
            series_code = row.get("SeriesCode")
            if isinstance(series_code, str) and series_code.strip():
                series_codes.add(series_code.strip())
            key = (year, sub_period)
            existing = values.get(key)
            if existing is not None and existing != value:
                raise _DuplicateSeriesError(indicator_id)
            values[key] = value
        if len(series_codes) > 1:
            raise _DuplicateSeriesError(indicator_id)
        return values

    def _fetch_gdp_growth(self, retrieved_at: datetime) -> MacroIndicator | None:
        rows = self._fetch_table_rows(
            self._gdp_table, "Q", [retrieved_at.year - 1, retrieved_at.year]
        )
        quarterly = self._series_values(
            rows, "real_gdp_growth", _QUARTER_RE, retrieved_at, monthly=False
        )
        if not quarterly:
            return None
        (year, quarter), value = max(quarterly.items())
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
        fetch_error: ProviderFetchError | None = None,
    ) -> MacroIndicator | None:
        if rows is None:
            if fetch_error is not None:
                raise fetch_error
            raise ProviderFetchError(_PROVIDER, "provider returned an error")
        monthly = self._series_values(rows, indicator_id, _MONTH_RE, retrieved_at, monthly=True)
        if not monthly:
            return None
        year, month = max(monthly)
        prior = monthly.get((year - 1, month))
        if prior is None or prior <= 0 or monthly[(year, month)] <= 0:
            return None
        value = (((monthly[(year, month)] / prior) - 1) * 100).quantize(
            Decimal("0.01"), rounding=ROUNDING_MODE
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
