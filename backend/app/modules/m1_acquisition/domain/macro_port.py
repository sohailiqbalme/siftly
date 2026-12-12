"""MacroDataSource port: one free official source per adapter (Treasury/BLS/BEA).

Each source owns a fixed set of canonical indicator ids and returns a partial
MacroSnapshot: fetched indicators plus per-indicator unavailable entries
carrying stable reason codes. A source may also raise ProviderFetchError;
the macro service then marks exactly that source's indicators unavailable
(one source down != all down). Paid/official-source adoption later = a new
adapter behind this same port.

The current sources describe the United States market only and are labelled
``market_code="US"`` everywhere; another market means new adapters behind
this port, never relabelling US series.
"""

from datetime import datetime
from typing import Protocol, runtime_checkable

from app.contracts.macro import MacroAttribution, MacroSnapshot

# Which source owns which canonical indicator ids (display order lives in
# contracts.macro.MACRO_INDICATOR_IDS).
TREASURY_INDICATOR_IDS: tuple[str, ...] = (
    "treasury_2y",
    "treasury_10y",
    "treasury_10y_2y_spread",
)
BLS_INDICATOR_IDS: tuple[str, ...] = (
    "cpi_yoy",
    "core_cpi_yoy",
    "unemployment_rate",
)
BEA_INDICATOR_IDS: tuple[str, ...] = (
    "real_gdp_growth",
    "pce_yoy",
    "core_pce_yoy",
)

# Attribution/disclaimer each agency requires beside its figures. The macro
# service stamps these onto every indicator/unavailable entry and the
# snapshot-level attributions list.
SOURCE_ATTRIBUTIONS: dict[str, MacroAttribution] = {
    "US Treasury": MacroAttribution(
        source="US Treasury",
        attribution=("U.S. Department of the Treasury, Daily Treasury Par Yield Curve Rates."),
        disclaimer="",
    ),
    "BLS": MacroAttribution(
        source="BLS",
        attribution="U.S. Bureau of Labor Statistics.",
        disclaimer=(
            "BLS.gov cannot vouch for the data or analyses derived from these "
            "data after the data have been retrieved from BLS.gov."
        ),
    ),
    "BEA": MacroAttribution(
        source="BEA",
        attribution=(
            "This product uses the Bureau of Economic Analysis (BEA) Data API "
            "but is not endorsed or certified by BEA."
        ),
        disclaimer="",
    ),
}


@runtime_checkable
class MacroDataSource(Protocol):
    """Replaceable macro adapter interface (one publishing agency per adapter)."""

    @property
    def source_name(self) -> str:
        """Publishing agency name shown to users, e.g. BLS."""

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        """Canonical indicator ids this source is responsible for."""

    @property
    def market_code(self) -> str:
        """Market/country this source describes, e.g. US."""

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        """Fetch this source's indicators (partial snapshot, fail-closed)."""
