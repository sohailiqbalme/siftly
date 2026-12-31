"""Peer comparison contracts (FR-7, FR-8, M5). Median and range only — never ranking."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.evidence import Evidence
from app.contracts.value_types import STRICT_FROZEN_CONFIG, StrictDecimal, UtcDatetime


class PeerValue(BaseModel):
    """One company's value for a compared metric, with fiscal/price date provenance."""

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    ticker: str = Field(min_length=1)
    # None when the peer has no period at all (excluded, AUD-022).
    period_end: date | None = None
    price_date: date | None = None
    value: StrictDecimal | None = None
    status: Literal["comparable", "not_comparable", "insufficient_data"]
    reason: str = ""
    # Comparability identity preserved per peer (RM-07).
    sector: str = ""
    period_type: str | None = None
    duration_kind: str | None = None
    unit: str = ""
    formula_version: str = ""
    fiscal_year_end_month: int | None = None
    # Phase 05 identity/flags (defaults keep stored snapshots readable):
    # market/geography, statement currency, restatement version, and
    # non-removing flags (outlier/negative/fiscal mismatch/...). A flag
    # never removes a value from the median/range; exclusion is `status`.
    market_code: str = ""
    currency: str = ""
    statement_version: int | None = None
    flags: list[str] = Field(default_factory=list)


CriterionStatus = Literal["matched", "different", "unknown", "not_available"]


class PeerCriterion(BaseModel):
    """One peer-selection criterion assessment (Phase 05).

    `unknown`/`not_available` is honest: segment mix, for example, is not
    stored, so it is never claimed matched. Detail names the compared
    values where they exist; it never invents a value.
    """

    model_config = STRICT_FROZEN_CONFIG

    criterion: Literal[
        "industry",
        "segment_mix",
        "size_revenue",
        "geography",
        "fiscal_dates",
        "accounting_basis",
        "operating_characteristics",
    ]
    status: CriterionStatus
    detail: str = ""


class PeerCohortMember(BaseModel):
    """One candidate's inclusion/exclusion decision with reasons (FR-7).

    Cohort inclusion is selection only. Per-metric eligibility (missing
    period, currency, formula version, ...) is decided again per metric
    in `PeerValue.status`; a cohort member can still be excluded from
    one metric's median with its reason recorded there.
    """

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    ticker: str = ""
    name: str = ""
    sector: str = ""
    market_code: str = ""
    included: bool
    reasons: list[str] = Field(default_factory=list)
    criteria: list[PeerCriterion] = Field(default_factory=list)


class PeerSuggestion(BaseModel):
    """Automatic peer cohort: included and excluded candidates (FR-7).

    Excluded candidates are listed with reasons, never silently dropped.
    Ordering is by selection-criteria closeness then company id; it is
    not a performance ranking and carries no metric value.
    """

    model_config = STRICT_FROZEN_CONFIG

    target_company_id: str = Field(min_length=1)
    selection_mode: Literal["automatic"] = "automatic"
    included_company_ids: list[str] = Field(default_factory=list)
    members: list[PeerCohortMember] = Field(default_factory=list)
    reason: str = ""
    contract_version: str = Field(default="1.0.0", min_length=1)


class CommonSizeRow(BaseModel):
    """One statement line as a share of its base line (professional view)."""

    model_config = STRICT_FROZEN_CONFIG

    item: str = Field(min_length=1)
    value: StrictDecimal | None = None
    base_item: str = Field(min_length=1)
    base_value: StrictDecimal | None = None
    share: StrictDecimal | None = None
    status: Literal["computed", "not_available"]
    reason: str = ""


class CompanyCommonSize(BaseModel):
    """Common-size statement for one company/period, or honest absence."""

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    period_end: date | None = None
    period_type: str | None = None
    currency: str = ""
    statement_version: int | None = None
    status: Literal["available", "not_available"]
    reason: str = ""
    rows: list[CommonSizeRow] = Field(default_factory=list)
    excluded_items: list[str] = Field(default_factory=list)


class MetricTrend(BaseModel):
    """Multi-year trend + CAGR for one company/metric identity.

    One period type + duration kind + unit + formula version only:
    annual, quarterly, cumulative/TTM-like spans are never mixed in one
    trend. CAGR is present only for positive start/end values over a
    positive year span; otherwise `cagr_reason` says why.
    """

    model_config = STRICT_FROZEN_CONFIG

    company_id: str = Field(min_length=1)
    metric_id: str = Field(min_length=1)
    name: str = ""
    unit: str = ""
    period_type: str | None = None
    duration_kind: str | None = None
    formula_version: str = ""
    periods: list[date] = Field(default_factory=list)
    values: list[StrictDecimal | None] = Field(default_factory=list)
    cagr: StrictDecimal | None = None
    cagr_reason: str = ""
    missing_periods: list[date] = Field(default_factory=list)


class ProfessionalComparison(BaseModel):
    """Professional peer view data (Phase 05): statements/trends/groups.

    `metric_groups` maps a plain group name (margins, cash flow,
    efficiency, liquidity, leverage, dividends, valuation, exposure)
    to the metric ids in it; exposure has no stored company-level data
    source and is listed with an empty list plus a note, never filled.
    Accounting adjustments are listed, not silently applied: the only
    adjustment this system records is a restated statement version.
    """

    model_config = STRICT_FROZEN_CONFIG

    target_company_id: str = Field(min_length=1)
    peer_company_ids: list[str] = Field(default_factory=list)
    period_start: date | None = None
    period_end: date | None = None
    common_size: list[CompanyCommonSize] = Field(default_factory=list)
    trends: list[MetricTrend] = Field(default_factory=list)
    metric_groups: dict[str, list[str]] = Field(default_factory=dict)
    accounting_adjustments: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    contract_version: str = Field(default="1.0.0", min_length=1)


class PeerMetricComparison(BaseModel):
    """Median and range comparison across peers — no ranking or best-company score (FR-8)."""

    model_config = STRICT_FROZEN_CONFIG

    metric_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    target_company_id: str = Field(min_length=1)
    target_position: Literal["above_median", "below_median", "at_median", "not_comparable"]
    peer_median: StrictDecimal | None = None
    peer_min: StrictDecimal | None = None
    peer_max: StrictDecimal | None = None
    status: Literal["comparable", "insufficient_peers", "not_comparable"]
    reason: str = ""
    fiscal_year_mismatch_flagged: bool = False
    peer_values: list[PeerValue] = Field(default_factory=list)
    # Eligible/excluded accounting (RM-07): the median is over eligible
    # peers only and min_peers is never silently reduced.
    eligible_peer_count: int = 0
    excluded_peer_count: int = 0
    min_peers: int = 0
    target_value: StrictDecimal | None = None
    difference_from_median: StrictDecimal | None = None
    # Normalisation actually applied, in plain words (Phase 05): unit,
    # period/duration identity, formula version, currency treatment.
    # Empty only for snapshots stored before this field existed.
    normalization: str = ""
    # Plain, non-causal reading of the difference. It describes the
    # arithmetic gap only; it never claims why the gap exists.
    driver_note: str = ""
    evidence: Evidence
    contract_version: str = Field(default="1.0.0", min_length=1)


class PeerComparison(BaseModel):
    """Full peer-comparison result for a target company and selected peer set."""

    model_config = STRICT_FROZEN_CONFIG

    comparison_id: str = Field(min_length=1)
    target_company_id: str = Field(min_length=1)
    peer_company_ids: list[str] = Field(default_factory=list)
    comparisons: list[PeerMetricComparison] = Field(default_factory=list)
    created_at: UtcDatetime
    # How the cohort was chosen. `unknown` only for snapshots stored
    # before selection mode was recorded; never guessed on read-back.
    selection_mode: Literal["manual", "automatic", "unknown"] = "unknown"
    cohort: list[PeerCohortMember] = Field(default_factory=list)
    contract_version: str = Field(default="1.0.0", min_length=1)
