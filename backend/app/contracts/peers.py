"""DRAFT: Peer comparison contracts (FR-7, FR-8, M5). Needs team approval.

Enforces median and range only — never ranking or 'best company'.
"""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.evidence import Evidence


class PeerValue(BaseModel):
    """One company's value for a compared metric, with fiscal/price date provenance."""

    company_id: str
    ticker: str
    period_end: date
    price_date: date | None = None
    value: Decimal | None = None
    status: Literal["comparable", "not_comparable", "insufficient_data"]
    reason: str = ""


class PeerMetricComparison(BaseModel):
    """Median and range comparison across peers — no ranking or best-company score (FR-8)."""

    metric_id: str
    name: str
    target_company_id: str
    target_position: Literal["above_median", "below_median", "at_median", "not_comparable"]
    peer_median: Decimal | None = None
    peer_min: Decimal | None = None
    peer_max: Decimal | None = None
    status: Literal["comparable", "insufficient_peers", "not_comparable"]
    reason: str = ""
    fiscal_year_mismatch_flagged: bool = False
    peer_values: list[PeerValue] = Field(default_factory=list)
    evidence: Evidence


class PeerComparison(BaseModel):
    """Full peer-comparison result for a target company and selected peer set."""

    target_company_id: str
    peer_company_ids: list[str]
    comparisons: list[PeerMetricComparison] = Field(default_factory=list)
