"""DRAFT: Financial metric contracts (FR-4, M3). Needs team approval."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.contracts.evidence import Evidence

MetricStatus = Literal["computed", "not_applicable", "insufficient_data"]


class MetricValue(BaseModel):
    """Deterministic metric calculation paired with its Evidence record."""

    metric_id: str
    name: str
    period_end: date
    status: Literal["computed"] = "computed"
    value: Decimal
    unit: str
    evidence: Evidence


class MetricUnavailable(BaseModel):
    """Explicit fail-closed result when inputs are missing or metric does not apply (FR-4)."""

    metric_id: str
    name: str
    period_end: date
    status: Literal["not_applicable", "insufficient_data"]
    reason: str
