"""Universal market-independent canonical contracts and MarketDataSource port (FR-2, FR-3, M2)."""

from datetime import date
from typing import Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field, field_validator, model_validator

from app.contracts.value_types import STRICT_FROZEN_CONFIG, StrictDecimal, UtcDatetime


class Market(BaseModel):
    """Country or regional securities market, independent of data provider (FR-3, ADR-0001)."""

    model_config = STRICT_FROZEN_CONFIG

    code: str = Field(min_length=1, description="Market code, e.g. US, PK.")
    name: str = Field(min_length=1)
    currency: str = Field(min_length=3, max_length=3, description="ISO 4217 currency code.")
    contract_version: str = Field(default="1.0.0", min_length=1)


class Exchange(BaseModel):
    """Stock exchange within a market (FR-3)."""

    model_config = STRICT_FROZEN_CONFIG

    mic: str = Field(min_length=1, description="ISO 10383 Market Identifier Code.")
    name: str = Field(min_length=1)
    market_code: str = Field(min_length=1)
    contract_version: str = Field(default="1.0.0", min_length=1)


class Company(BaseModel):
    """Canonical listed company entity supporting any market, sector, and fiscal year-end."""

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    sector: str = Field(min_length=1)
    market_code: str = Field(min_length=1)
    fiscal_year_end_month: int = Field(ge=1, le=12)
    external_ids: dict[str, str] = Field(
        default_factory=dict,
        description="Adapter-supplied identifiers, e.g. {'sec_cik': '0000000000'}.",
    )
    contract_version: str = Field(default="1.0.0", min_length=1)


class Instrument(BaseModel):
    """Tradable equity instrument linked to a canonical company and exchange (FR-3)."""

    model_config = STRICT_FROZEN_CONFIG

    instrument_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    ticker: str = Field(min_length=1)
    exchange_mic: str = Field(min_length=1)
    currency: str = Field(min_length=3, max_length=3)
    contract_version: str = Field(default="1.0.0", min_length=1)


class FinancialStatement(BaseModel):
    """Normalized periodic financial statement line items (Decimal amounts, UTC filed_at)."""

    model_config = STRICT_FROZEN_CONFIG

    statement_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    filing_type: Literal["10-K", "10-Q", "8-K", "annual", "quarterly"]
    period_end: date
    period_type: Literal["annual", "quarterly"]
    currency: str = Field(min_length=3, max_length=3)
    provider: str = Field(min_length=1)
    filing_reference: str = Field(min_length=1)
    filed_at: UtcDatetime
    items: dict[str, StrictDecimal] = Field(default_factory=dict)
    # Provenance per canonical item: the exact source concept the value was
    # reported under, e.g. {"gross_profit": "us-gaap:GrossProfit"}. Empty for
    # legacy rows stored before provenance was recorded (honestly unknown,
    # never guessed). An alternate tag for the same reported line is only
    # acceptable when it is disclosed here and in the metric Evidence.
    item_sources: dict[str, str] = Field(default_factory=dict)
    contract_version: str = Field(default="1.0.0", min_length=1)


PriceAdjustment = Literal[
    "unadjusted",
    "split_adjusted",
    "dividend_adjusted",
    "split_and_dividend_adjusted",
]


class PriceBar(BaseModel):
    """Normalized daily market price observation (OHLC as Decimal, non-negative volume).

    Provenance travels with the bar: provider, adjustment basis, retrieval
    time, and the listing identity (symbol / exchange MIC / market) the
    adapter verified against the request. Optional provenance fields are
    ``None`` only for legacy rows stored before they were recorded — never
    silently defaulted to a guessed value.
    """

    model_config = STRICT_FROZEN_CONFIG

    instrument_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    trade_date: date
    currency: str = Field(min_length=3, max_length=3)
    open: StrictDecimal
    high: StrictDecimal
    low: StrictDecimal
    close: StrictDecimal
    volume: int = Field(ge=0)
    provider: str = Field(min_length=1)
    adjustment: PriceAdjustment | None = Field(
        default=None,
        description="Adjustment basis the provider was asked for, e.g. unadjusted.",
    )
    retrieved_at: UtcDatetime | None = Field(
        default=None, description="When this bar was fetched from the provider (UTC)."
    )
    symbol: str | None = Field(default=None, description="Provider-verified listing symbol.")
    exchange_mic: str | None = Field(
        default=None, description="Provider-verified exchange MIC, e.g. XNAS."
    )
    market_code: str | None = Field(default=None, description="Market code, e.g. US, PK.")
    contract_version: str = Field(default="1.0.0", min_length=1)

    @field_validator("currency")
    @classmethod
    def _currency_shape(cls, value: str) -> str:
        """Currency is an uppercase ISO 4217 alphabetic code, never a default."""
        clean = value.strip().upper()
        if len(clean) != 3 or not clean.isalpha():
            raise ValueError("PriceBar currency must be a 3-letter ISO 4217 code")
        return clean

    @model_validator(mode="after")
    def validate_price_bounds(self) -> "PriceBar":
        """Ensure OHLC prices are non-negative and high >= low."""
        if min(self.open, self.high, self.low, self.close) < 0:
            raise ValueError("PriceBar OHLC values must be non-negative")
        if self.high < self.low:
            raise ValueError("PriceBar high must be >= low")
        return self


class QualityFlag(BaseModel):
    """Validation issue or data-quality warning raised during M2 normalization (FR-3)."""

    model_config = STRICT_FROZEN_CONFIG

    code: str = Field(min_length=1)
    severity: Literal["warning", "error"]
    field: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class DataQualityReport(BaseModel):
    """Data-quality and availability summary attached to an analysis (FR-3)."""

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    passed: bool
    flags: list[QualityFlag] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    stale_inputs: list[str] = Field(default_factory=list)
    contract_version: str = Field(default="1.0.0", min_length=1)


@runtime_checkable
class MarketDataSource(Protocol):
    """Replaceable market-price adapter interface (FR-2, ADR-0007).

    The caller states the identity it expects (market, currency, exchange);
    an adapter must verify the provider's returned symbol/exchange/currency
    against that identity and fail closed on any mismatch or missing field.
    Bars are never relabelled to the requested identity.
    """

    @property
    def provider_name(self) -> str:
        """Stable identifier of the licensed market-data provider."""

    @property
    def licence_tier_note(self) -> str:
        """Licence constraint summary (e.g. internal-use only; never republish raw prices)."""

    def fetch_daily_prices(
        self,
        symbol: str,
        market_code: str,
        start_date: date,
        end_date: date,
        *,
        expected_currency: str,
        expected_exchange_mic: str | None = None,
    ) -> list[PriceBar]:
        """Retrieve normalized daily PriceBars for `symbol` in `market_code` over date range.

        ``expected_currency`` / ``expected_exchange_mic`` are the listing
        identity the caller persisted; returned bars must match them.
        """

    def health_check(self) -> bool:
        """Return True if the provider endpoint is reachable and healthy."""
