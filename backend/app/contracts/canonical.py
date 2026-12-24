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


FilingType = Literal["10-K", "10-K/A", "10-Q", "10-Q/A", "8-K", "annual", "quarterly"]

# Duration one statement line actually covers (AUD-007). A 10-Q income
# line is one quarter while its cash-flow lines are year-to-date
# cumulative; storing both under one quarterly statement without this
# metadata silently mixes durations in every flow formula.
ItemDurationKind = Literal["annual", "quarterly", "cumulative", "point_in_time", "unknown"]


class ItemDuration(BaseModel):
    """The period one reported line item covers, with derivation provenance.

    ``kind`` is explicit: ``annual`` (full year), ``quarterly`` (one
    standalone quarter), ``cumulative`` (year-to-date span longer than
    one quarter), ``point_in_time`` (balance-sheet instant) or
    ``unknown`` (the source did not state a start date — never assumed).
    ``derived`` marks a standalone value the engine derived by
    subtracting a compatible cumulative predecessor; ``derivation``
    then names both cumulative inputs so the figure stays auditable.
    """

    model_config = STRICT_FROZEN_CONFIG

    kind: ItemDurationKind
    period_start: date | None = None
    period_end: date
    duration_days: int | None = Field(default=None, ge=0)
    derived: bool = False
    derivation: str = ""

    @model_validator(mode="after")
    def _bounds(self) -> "ItemDuration":
        if self.period_start is not None and self.period_start > self.period_end:
            raise ValueError("item duration period_start must not be after period_end")
        if self.derived and not self.derivation.strip():
            raise ValueError("a derived item duration must name its derivation")
        return self


def filing_family(filing_type: str) -> str:
    """Lineage family: an amendment belongs to its original form's family.

    ``10-K/A`` restates a ``10-K`` period and ``10-Q/A`` a ``10-Q`` period,
    so versioning/selection group them together; ``8-K`` is its own family
    and never supersedes a periodic statement.
    """
    return {"10-K/A": "10-K", "10-Q/A": "10-Q"}.get(filing_type, filing_type)


class FinancialStatement(BaseModel):
    """Normalized periodic financial statement line items (Decimal amounts, UTC filed_at)."""

    model_config = STRICT_FROZEN_CONFIG

    statement_id: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    filing_type: FilingType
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
    # Per-item duration metadata (AUD-007): which span each line covers.
    # Empty only for legacy rows stored before durations were recorded;
    # a missing entry is honestly unknown, never assumed standalone.
    item_durations: dict[str, ItemDuration] = Field(default_factory=dict)
    # Date/version provenance (RM-04/RM-05). Every field is explicit:
    # ``None`` means the source did not state it — never a fabricated
    # epoch/filing-date substitute. ``period_start``/``period_end`` bound
    # the reporting period, ``filed_at`` is the filing date,
    # ``acceptance_at`` the provider publication/acceptance time when
    # stated, and ``retrieved_at`` when this system fetched it.
    # ``version``/``supersedes_statement_id`` form the restatement chain
    # within one (company, family, period_type, period_end, provider)
    # lineage: a restatement or amendment is a new versioned row, the
    # superseded row is retained unchanged.
    period_start: date | None = None
    acceptance_at: UtcDatetime | None = None
    retrieved_at: UtcDatetime | None = None
    version: int = Field(default=1, ge=1)
    supersedes_statement_id: str | None = None
    contract_version: str = Field(default="1.0.0", min_length=1)

    @property
    def is_amendment(self) -> bool:
        """True for amendment forms (10-K/A, 10-Q/A)."""
        return self.filing_type.endswith("/A")

    @model_validator(mode="after")
    def _period_bounds(self) -> "FinancialStatement":
        if self.period_start is not None and self.period_start > self.period_end:
            raise ValueError("period_start must not be after period_end")
        if self.supersedes_statement_id == self.statement_id:
            raise ValueError("a statement cannot supersede itself")
        return self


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
    version: int | None = Field(
        default=None,
        ge=1,
        description="Provider-correction version of this bar; None for legacy rows.",
    )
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
