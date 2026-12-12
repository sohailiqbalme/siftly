"""MacroDataSource port: one free official source per adapter (Treasury/BLS/BEA).

Each source owns a fixed set of canonical indicator ids and returns a partial
MacroSnapshot: fetched indicators plus per-indicator unavailable entries.
A source may also raise ProviderFetchError; the macro service then marks
exactly that source's indicators unavailable (one source down != all down).
Paid/official-source adoption later = a new adapter behind this same port.
"""

from datetime import datetime
from typing import Protocol, runtime_checkable

from app.contracts.macro import MacroSnapshot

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


@runtime_checkable
class MacroDataSource(Protocol):
    """Replaceable macro adapter interface (one publishing agency per adapter)."""

    @property
    def source_name(self) -> str:
        """Publishing agency name shown to users, e.g. BLS."""

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        """Canonical indicator ids this source is responsible for."""

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        """Fetch this source's indicators (partial snapshot, fail-closed)."""
