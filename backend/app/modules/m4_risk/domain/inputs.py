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
    # Canonical sector + period identity of the evaluated period, so a
    # rule can honour sector applicability and never mix durations.
    sector: str = "Unknown"
    period_type: str = "annual"
    duration_kind: str = "annual"
    # Why no consecutive prior period exists (gap), when applicable.
    prior_gap_reason: str | None = None
    # Price-provider state for RULE-008: provider_disabled |
    # missing_credentials | unavailable | stale | invalid | corrupt |
    # available | unknown. Data-quality state is kept separate from
    # financial risk: an unconfigured provider is not corrupt data.
    price_data_state: str = "unknown"
    price_data_detail: str = ""


def computed_value(inputs: RuleInputs, metric_id: str) -> Decimal | None:
    """Return a metric's Decimal value when it computed, else None.

    A metric whose M3 status is not `computed` is an unavailable input for
    the rule that needs it — the rule must say so, never guess a value.
    """
    result = inputs.metrics.get(metric_id)
    if result is None or result.status != "computed":
        return None
    # Identity guard (AUD-028): a metric from another period, period
    # type or duration kind must never feed this period's rule.
    if result.period_end != inputs.period_end:
        return None
    if result.period_type is not None and result.period_type != inputs.period_type:
        return None
    if result.duration_kind is not None and result.duration_kind != inputs.duration_kind:
        return None
    return result.value


def metric_unavailable_reason(inputs: RuleInputs, metric_id: str) -> str:
    """Explain why a metric cannot be used by a rule (missing or not computed)."""
    result = inputs.metrics.get(metric_id)
    if result is None:
        return f"{metric_id} was not calculated for this period"
    if result.status == "computed" and computed_value(inputs, metric_id) is None:
        return (
            f"{metric_id} result identity does not match this period "
            f"({result.period_end}, {result.period_type}, {result.duration_kind})"
        )
    if result.status == "computed":
        return f"{metric_id} computed"
    return f"{metric_id} is {result.status}: {result.reason}"


def statement_item(statement: FinancialStatement | None, key: str) -> Decimal | None:
    """Return one validated statement item, or None when it is not reported."""
    if statement is None:
        return None
    return statement.items.get(key)


def statement_flow_blocker(inputs: RuleInputs, *items: str) -> str | None:
    """Why statement flow items cannot be compared across periods, or None.

    A gap between current and prior periods, a period-type/currency
    mismatch, or a cumulative year-to-date flow on either side blocks
    direction rules (RULE-006/007): comparing YTD cash flow with a
    standalone quarter would invent a divergence.
    """
    if inputs.prior_gap_reason is not None:
        return inputs.prior_gap_reason
    current, prior = inputs.current_statement, inputs.prior_statement
    if current is None or prior is None:
        return None  # missing-statement handling stays with each rule
    if current.period_type != prior.period_type:
        return (
            f"current period is {current.period_type} but prior period is "
            f"{prior.period_type}; durations are not comparable"
        )
    if current.currency != prior.currency:
        return (
            f"current statement currency {current.currency} differs from "
            f"prior {prior.currency}; no conversion is invented"
        )
    # Cash-flow lines a legacy quarterly row may hold as year-to-date
    # (pre-RM-06 parser, AUD-007); without duration metadata their span
    # cannot be proven standalone.
    legacy_ambiguous = {
        "operating_cash_flow",
        "capital_expenditure",
        "depreciation_and_amortisation",
        "dividends_paid",
    }
    for label, statement in (("this period", current), ("last period", prior)):
        for item in items:
            duration = statement.item_durations.get(item)
            if duration is None:
                if statement.period_type == "quarterly" and item in legacy_ambiguous:
                    return (
                        f"{item} {label} is a legacy quarterly cash-flow "
                        "value with no recorded duration; whether it "
                        "covers one quarter or a year-to-date span cannot "
                        "be proven, so the direction comparison cannot "
                        "be judged"
                    )
                continue
            if duration.kind == "cumulative":
                return (
                    f"{item} {label} is a cumulative year-to-date value, "
                    "not a standalone period flow, so the direction "
                    "comparison cannot be judged"
                )
            if duration.kind == "unknown":
                return (
                    f"{item} {label} has an unknown duration, so it "
                    "cannot be assumed to cover the same span as the "
                    "other period and the direction comparison cannot "
                    "be judged"
                )
            if duration.kind in ("annual", "quarterly") and (
                duration.kind != statement.period_type
            ):
                return (
                    f"{item} {label} covers a {duration.kind} span on a "
                    f"{statement.period_type} statement; incompatible "
                    "durations are never compared"
                )
    return None
