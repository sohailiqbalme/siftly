"""DRAFT: Risk and divergence finding contract (FR-5, FR-6, M4). Needs team approval."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.evidence import Evidence

FindingLabel = Literal["risk_finding", "neutral_observation"]


class RiskFinding(BaseModel):
    """Structured deterministic risk or divergence finding (FR-5)."""

    rule_id: str
    name: str
    label: FindingLabel
    triggered: bool
    threshold_version: str
    affected_periods: list[date] = Field(default_factory=list)
    reason: str
    evidence: Evidence
