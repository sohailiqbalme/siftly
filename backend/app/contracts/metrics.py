"""Deterministic financial metric contract (FR-4, M3)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.contracts.evidence import Evidence
from app.contracts.value_types import STRICT_FROZEN_CONFIG, StrictDecimal

MetricStatus = Literal["computed", "not_applicable", "insufficient_data"]
MetricDirection = Literal["up", "down", "flat"]
MetricPeriodType = Literal["annual", "quarterly"]
# Duration actually covered by the inputs: a full year, one quarter, a
# year-to-date cumulative span, or a point-in-time (balance-sheet) value.
# Annual, quarterly and cumulative results are never trended together.
MetricDurationKind = Literal["annual", "quarterly", "cumulative", "point_in_time"]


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
    # Reporting period identity, persisted with the result (AUD-008).
    # None only for legacy rows whose type could not be proven during
    # backfill — unknown is never assumed annual, and unknown rows are
    # never trended against known annual/quarterly/cumulative rows.
    period_type: MetricPeriodType | None = None
    duration_kind: MetricDurationKind | None = None
    # Trend vs the previous period of the same metric (Step 5, D2). Trend fields are
    # derived at calculation time from the previous period's stored row; they are not
    # stored in the metric_results table. Empty when there is no previous value.
    # TODO(supervisor): confirm these three optional trend fields (spec M3 D2).
    previous_value: StrictDecimal | None = None
    change: StrictDecimal | None = None
    direction: MetricDirection | None = None

    @model_validator(mode="after")
    def validate_period_identity(self) -> "MetricResult":
        """Period type and duration kind must agree when both are known."""
        if self.period_type == "annual" and self.duration_kind in ("quarterly", "cumulative"):
            raise ValueError("annual result cannot carry a quarterly/cumulative duration")
        if self.period_type == "quarterly" and self.duration_kind == "annual":
            raise ValueError("quarterly result cannot carry an annual duration")
        return self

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
            if (
                self.previous_value is not None
                or self.change is not None
                or self.direction is not None
            ):
                raise ValueError("Unavailable MetricResult must not carry trend fields")
        if self.previous_value is not None:
            if self.status != "computed" or self.value is None:
                raise ValueError("A trend needs a computed current value")
            if self.change is None or self.direction is None:
                raise ValueError("A trend needs both change and direction")
            if self.change != self.value - self.previous_value:
                raise ValueError("Trend change must equal value - previous_value")
            expected_direction: MetricDirection = (
                "up" if self.change > 0 else "down" if self.change < 0 else "flat"
            )
            if self.direction != expected_direction:
                raise ValueError("Trend direction must match the sign of change")
        elif self.change is not None or self.direction is not None:
            raise ValueError("change/direction need a previous_value")
        return self
