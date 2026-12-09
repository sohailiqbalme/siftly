# m4_risk — the validated inputs one risk rule may read (FR-5).
"""One frozen bundle per evaluation: latest-period metrics, metric history,
the current and prior validated statements (same period_type), the latest
FR-3 validation report (or None), and the threshold set. Rules read only
this bundle — they never touch the database."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.contracts.canonical import DataQualityReport, FinancialStatement
from app.contracts.metrics import MetricResult
from app.modules.m4_risk.domain.thresholds import ThresholdSet


@dataclass(frozen=True)
class RuleInputs:
    """Everything one risk rule needs, already validated (FR-5)."""

    company_id: str
    period_end: date
    # Latest-period metrics by metric id (MET-009, MET-010, ...).
    metrics: dict[str, MetricResult]
    # Metric history by metric id, oldest first, same period_type only.
    metric_history: dict[str, tuple[MetricResult, ...]]
    current_statement: FinancialStatement | None
    prior_statement: FinancialStatement | None
    validation_report: DataQualityReport | None
    thresholds: ThresholdSet


def computed_value(inputs: RuleInputs, metric_id: str) -> Decimal | None:
    """Return a metric's Decimal value when it computed, else None.

    A metric whose M3 status is not `computed` is an unavailable input for
    the rule that needs it — the rule must say so, never guess a value.
    """
    result = inputs.metrics.get(metric_id)
    if result is None or result.status != "computed":
        return None
    return result.value


def metric_unavailable_reason(inputs: RuleInputs, metric_id: str) -> str:
    """Explain why a metric cannot be used by a rule (missing or not computed)."""
    result = inputs.metrics.get(metric_id)
    if result is None:
        return f"{metric_id} was not calculated for this period"
    if result.status == "computed":
        return f"{metric_id} computed"
    return f"{metric_id} is {result.status}: {result.reason}"


def statement_item(statement: FinancialStatement | None, key: str) -> Decimal | None:
    """Return one validated statement item, or None when it is not reported."""
    if statement is None:
        return None
    return statement.items.get(key)
