"""Deterministic financial metric contract (FR-4, M3)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.contracts.evidence import Evidence
from app.contracts.value_types import STRICT_FROZEN_CONFIG, StrictDecimal

MetricStatus = Literal["computed", "not_applicable", "insufficient_data"]


class MetricResult(BaseModel):
    """Calculated metric or explicit fail-closed unavailability for a company/period (FR-4)."""

    model_config = STRICT_FROZEN_CONFIG

    metric_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    period_end: date
    status: MetricStatus
    value: StrictDecimal | None = None
    unit: str = ""
    reason: str = ""
    version: str = Field(min_length=1)
    evidence: Evidence
    contract_version: str = Field(default="1.0.0", min_length=1)

    @model_validator(mode="after")
    def validate_status_and_value(self) -> "MetricResult":
        """Enforce fail-closed value/reason consistency across metric statuses."""
        if self.status == "computed" and self.value is None:
            raise ValueError("Computed MetricResult must carry a Decimal value")
        if self.status != "computed":
            if self.value is not None:
                raise ValueError("Unavailable MetricResult must have value=None")
            if not self.reason.strip():
                raise ValueError("Unavailable MetricResult must explain why in reason")
        return self
