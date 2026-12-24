"""Macroeconomic indicator contracts (free official sources: Treasury, BLS, BEA).

Values are Decimal-safe strings, never floats. Derived values (yield spread,
year-on-year changes computed from index levels) are labelled ``derived`` so
the UI can say so honestly. An indicator that cannot be fetched is reported
in ``unavailable`` with its source and a stable ``reason_code`` (never an
English sentence and never an environment-variable name) so the frontend can
translate it through i18n — never invented (FR-24).

Every indicator carries its market/country dimension (the current sources
are United States sources, labelled ``US``), the retrieval date, and the
publishing agency's attribution/disclaimer text required by its terms.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, Field, field_validator, model_validator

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

# Stable machine-readable reasons an indicator is unavailable. The frontend
# maps each code to an English/Urdu i18n string; codes are never renamed
# without a matching frontend change.
MACRO_REASON_CODES: tuple[str, ...] = (
    "not_configured",
    "source_unavailable",
    "insufficient_data",
    "duplicate_series",
    "invalid_observation",
    "implausible_value",
    "future_observation",
    "stale_observation",
    "unsupported_market",
    "rate_limited",
    "authentication_failed",
    "quota_exhausted",
)

_REASON_CODE_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
_MARKET_CODE_PATTERN = re.compile(r"^[A-Z]{2,8}$")


def _validate_market_code(value: str) -> str:
    """Market/country codes are short uppercase codes, e.g. US, PK."""
    clean = value.strip().upper()
    if not _MARKET_CODE_PATTERN.fullmatch(clean):
        raise ValueError("market_code must be a short uppercase code, e.g. US")
    return clean


class MacroAttribution(BaseModel):
    """Attribution + disclaimer a publishing agency requires beside its data."""

    model_config = STRICT_FROZEN_CONFIG

    source: str = Field(min_length=1, description="Publishing agency, e.g. BLS.")
    attribution: str = Field(min_length=1)
    disclaimer: str = Field(default="")
    contract_version: str = Field(default="1.0.0", min_length=1)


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
    retrieved_on: date | None = Field(
        default=None, description="Calendar date (UTC) retrieved, for citation."
    )
    derived: bool = Field(description="True when computed by us (spread, YoY).")
    market_code: str = Field(
        default="US",
        description="Market/country this series describes; current sources are US.",
    )
    attribution: str = Field(default="", description="Agency attribution shown with the figure.")
    disclaimer: str = Field(default="", description="Agency disclaimer shown with the figure.")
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

    @field_validator("market_code")
    @classmethod
    def _market_code_shape(cls, value: str) -> str:
        return _validate_market_code(value)

    @model_validator(mode="after")
    def _fill_retrieved_on(self) -> "MacroIndicator":
        """retrieved_on always mirrors retrieved_at's UTC calendar date."""
        expected = self.retrieved_at.date()
        if self.retrieved_on != expected:
            object.__setattr__(self, "retrieved_on", expected)
        return self


class MacroUnavailable(BaseModel):
    """One indicator that could not be fetched, with a stable reason code."""

    model_config = STRICT_FROZEN_CONFIG

    id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    reason_code: str = Field(
        min_length=1,
        description="Stable code from MACRO_REASON_CODES; frontend translates it.",
    )
    market_code: str = Field(default="US")
    attribution: str = Field(default="")
    disclaimer: str = Field(default="")
    contract_version: str = Field(default="1.0.0", min_length=1)

    @field_validator("reason_code")
    @classmethod
    def _reason_code_shape(cls, value: str) -> str:
        """Reason codes are lowercase snake_case, never sentences or env names."""
        if not _REASON_CODE_PATTERN.fullmatch(value):
            raise ValueError("reason_code must be a lowercase snake_case code")
        return value

    @field_validator("market_code")
    @classmethod
    def _market_code_shape(cls, value: str) -> str:
        return _validate_market_code(value)


class MacroSnapshot(BaseModel):
    """All macro indicators: fetched ones plus per-indicator unavailable ones."""

    model_config = STRICT_FROZEN_CONFIG

    indicators: list[MacroIndicator] = Field(default_factory=list)
    unavailable: list[MacroUnavailable] = Field(default_factory=list)
    market_code: str = Field(
        default="US",
        description="Market/country the snapshot describes; current sources are US.",
    )
    retrieved_at: UtcDatetime | None = Field(
        default=None, description="When this snapshot was fetched (UTC)."
    )
    retrieved_on: date | None = Field(
        default=None, description="Calendar date (UTC) retrieved, for citation."
    )
    attributions: list[MacroAttribution] = Field(default_factory=list)
    contract_version: str = Field(default="1.0.0", min_length=1)

    @field_validator("market_code")
    @classmethod
    def _market_code_shape(cls, value: str) -> str:
        return _validate_market_code(value)

    @model_validator(mode="after")
    def _market_consistency(self) -> "MacroSnapshot":
        """Every entry must describe the snapshot's market, never a mix."""
        for indicator in self.indicators:
            if indicator.market_code != self.market_code:
                raise ValueError("macro entries must match the snapshot market_code")
        for entry in self.unavailable:
            if entry.market_code != self.market_code:
                raise ValueError("macro entries must match the snapshot market_code")
        expected = self.retrieved_at.date() if self.retrieved_at is not None else None
        if self.retrieved_on != expected:
            object.__setattr__(self, "retrieved_on", expected)
        return self
