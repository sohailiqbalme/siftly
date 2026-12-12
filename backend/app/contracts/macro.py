"""Macroeconomic indicator contracts (free official sources: Treasury, BLS, BEA).

Values are Decimal-safe strings, never floats. Derived values (yield spread,
year-on-year changes computed from index levels) are labelled ``derived`` so
the UI can say so honestly. An indicator that cannot be fetched is reported
in ``unavailable`` with its source and reason — never invented (FR-24).
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, Field, field_validator

from app.contracts.value_types import STRICT_FROZEN_CONFIG, UtcDatetime

# Canonical indicator ids, in display order. The frontend maps id -> i18n label.
MACRO_INDICATOR_IDS: tuple[str, ...] = (
    "treasury_2y",
    "treasury_10y",
    "treasury_10y_2y_spread",
    "cpi_yoy",
    "core_cpi_yoy",
    "unemployment_rate",
    "real_gdp_growth",
    "pce_yoy",
    "core_pce_yoy",
)


class MacroIndicator(BaseModel):
    """One macroeconomic figure with full provenance (source + dates)."""

    model_config = STRICT_FROZEN_CONFIG

    id: str = Field(min_length=1, description="Canonical id, e.g. cpi_yoy.")
    source: str = Field(min_length=1, description="Publishing agency, e.g. BLS.")
    value: str = Field(min_length=1, description="Decimal value as a string.")
    unit: str = Field(min_length=1, description="e.g. percent, percentage_points.")
    period: str = Field(min_length=1, description="Reference period, e.g. 2026-10, 2026Q3.")
    observed_on: date = Field(description="End of the reference period.")
    retrieved_at: UtcDatetime
    derived: bool = Field(description="True when computed by us (spread, YoY).")
    contract_version: str = Field(default="1.0.0", min_length=1)

    @field_validator("value")
    @classmethod
    def _value_must_be_decimal(cls, value: str) -> str:
        """Reject any value that is not a finite Decimal string."""
        try:
            parsed = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError("MacroIndicator value must be a decimal string") from exc
        if not parsed.is_finite():
            raise ValueError("MacroIndicator value must be finite")
        return value


class MacroUnavailable(BaseModel):
    """One indicator that could not be fetched, with the honest reason."""

    model_config = STRICT_FROZEN_CONFIG

    id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    contract_version: str = Field(default="1.0.0", min_length=1)


class MacroSnapshot(BaseModel):
    """All macro indicators: fetched ones plus per-indicator unavailable ones."""

    model_config = STRICT_FROZEN_CONFIG

    indicators: list[MacroIndicator] = Field(default_factory=list)
    unavailable: list[MacroUnavailable] = Field(default_factory=list)
    contract_version: str = Field(default="1.0.0", min_length=1)
