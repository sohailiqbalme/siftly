"""Risk and divergence finding contract (FR-5, FR-6, M4)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.evidence import Evidence
from app.contracts.value_types import STRICT_FROZEN_CONFIG

FindingLabel = Literal["risk_finding", "neutral_observation"]


class RiskFinding(BaseModel):
    """Structured deterministic risk or divergence finding (FR-5, FR-6)."""

    model_config = STRICT_FROZEN_CONFIG

    finding_id: str = Field(min_length=1)
    rule_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    period_end: date
    label: FindingLabel
    triggered: bool
    threshold_version: str = Field(min_length=1)
    affected_periods: list[date] = Field(default_factory=list)
    reason: str = Field(min_length=1)
    evidence: Evidence
    contract_version: str = Field(default="1.0.0", min_length=1)
