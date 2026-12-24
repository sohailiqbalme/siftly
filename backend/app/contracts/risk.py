"""Risk and divergence finding contract (FR-5, FR-6, M4)."""

from datetime import date
from decimal import Decimal
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.contracts.evidence import Evidence
from app.contracts.value_types import STRICT_FROZEN_CONFIG, StrictDecimal

FindingLabel = Literal["risk_finding", "neutral_observation"]
# Explicit evaluation outcome (RM-07): missing data and unconfigured
# thresholds are never presented as a favourable "did not fire".
FindingStatus = Literal[
    "triggered",
    "not_triggered",
    "insufficient_data",
    "not_configured",
    "not_applicable",
    "data_quality",
    "cannot_judge",
]

ThresholdDistanceStatus = Literal[
    "distance_available",
    "limit_not_set",
    "figure_not_available",
    "not_enough_periods",
    "no_limit_for_this_check",
]
ThresholdLimitKind = Literal["minimum", "maximum", "periods_in_a_row", "none"]
ThresholdValueKind = Literal["multiple", "percent", "periods"]
ThresholdDirection = Literal["above_limit", "below_limit", "at_limit"]


class ThresholdDistance(BaseModel):
    """Deterministic distance of one figure to its configured limit (T10A).

    A distance exists only where a threshold is actually configured in
    `config/risk_rules.yaml` (supervisor-owned, FR-6). Where the threshold
    is null the status is `limit_not_set` and every distance field stays
    None — no threshold is ever invented. Rules with no threshold at all
    (RULE-006–RULE-008) report `no_limit_for_this_check`. This is plain
    arithmetic on the reported figure and the set limit: it is not advice,
    not a score and not a prediction.
    """

    model_config = STRICT_FROZEN_CONFIG

    metric_id: str | None = None
    threshold_key: str = ""
    limit_kind: ThresholdLimitKind = "none"
    value_kind: ThresholdValueKind = "multiple"
    status: ThresholdDistanceStatus
    value: StrictDecimal | None = None
    threshold: StrictDecimal | None = None
    # Absolute gap |value - threshold| in the figure's own unit.
    difference: StrictDecimal | None = None
    # Gap as a percent of the limit; None where that is not meaningful
    # (a zero limit, or a count of periods).
    percent_of_limit: StrictDecimal | None = None
    direction: ThresholdDirection | None = None

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        """Fail closed on any distance shape that could mislead a reader."""
        if self.status == "distance_available":
            if (
                self.value is None
                or self.threshold is None
                or self.difference is None
                or self.direction is None
            ):
                raise ValueError("distance_available needs value, threshold, difference, direction")
            if self.difference != abs(self.value - self.threshold):
                raise ValueError("difference must equal |value - threshold|")
            expected: ThresholdDirection = (
                "above_limit"
                if self.value > self.threshold
                else "below_limit"
                if self.value < self.threshold
                else "at_limit"
            )
            if self.direction != expected:
                raise ValueError("direction must match value compared with threshold")
            if self.percent_of_limit is not None:
                if self.threshold == 0:
                    raise ValueError("percent_of_limit is not meaningful for a zero limit")
                exact = self.difference / abs(self.threshold) * Decimal(100)
                if abs(self.percent_of_limit - exact) > Decimal("0.01"):
                    raise ValueError("percent_of_limit must equal difference / |threshold| * 100")
        elif self.status == "limit_not_set":
            if (
                self.threshold is not None
                or self.difference is not None
                or self.percent_of_limit is not None
                or self.direction is not None
            ):
                raise ValueError("limit_not_set must not carry a threshold or a distance")
        elif self.status in ("figure_not_available", "not_enough_periods"):
            if self.threshold is None:
                raise ValueError(f"{self.status} needs the configured threshold")
            if (
                self.value is not None
                or self.difference is not None
                or self.percent_of_limit is not None
                or self.direction is not None
            ):
                raise ValueError(f"{self.status} must not carry a value or a distance")
        elif self.status == "no_limit_for_this_check":
            if (
                self.metric_id is not None
                or self.value is not None
                or self.threshold is not None
                or self.difference is not None
                or self.percent_of_limit is not None
                or self.direction is not None
            ):
                raise ValueError("no_limit_for_this_check must not carry figures")
        return self


class RiskFinding(BaseModel):
    """Structured deterministic risk or divergence finding (FR-5, FR-6)."""

    model_config = STRICT_FROZEN_CONFIG

    finding_id: str = Field(min_length=1)
    rule_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    company_id: str = Field(min_length=1)
    period_end: date
    # Annual/quarterly identity of the evaluated period (migration 0013);
    # None only for findings stored before it was recorded.
    period_type: Literal["annual", "quarterly"] | None = None
    label: FindingLabel
    triggered: bool
    threshold_version: str = Field(min_length=1)
    affected_periods: list[date] = Field(default_factory=list)
    reason: str = Field(min_length=1)
    evidence: Evidence
    # One entry per threshold leg of the rule (T10A). Empty only for
    # findings stored before this field existed, or a rule that could
    # not be judged at all.
    threshold_distances: list[ThresholdDistance] = Field(default_factory=list)
    # RM-07 explicit outcome + period duration identity. Defaults keep
    # findings stored before these fields readable as cannot_judge/None
    # rather than inventing a favourable status for them.
    status: FindingStatus = "cannot_judge"
    duration_kind: Literal["annual", "quarterly", "cumulative", "point_in_time"] | None = None
    contract_version: str = Field(default="1.0.0", min_length=1)
