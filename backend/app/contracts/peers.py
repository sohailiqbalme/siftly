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
    period_end: date
    price_date: date | None = None
    value: StrictDecimal | None = None
    status: Literal["comparable", "not_comparable", "insufficient_data"]
    reason: str = ""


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
    contract_version: str = Field(default="1.0.0", min_length=1)
