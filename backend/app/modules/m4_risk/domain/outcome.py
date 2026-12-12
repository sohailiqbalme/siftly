# m4_risk — build a RiskFinding + its Evidence record from a rule outcome.
"""One builder for every rule, so every finding is labelled and evidenced
the same way (FR-5, FR-9). A fired rule is a risk finding; anything else is
a neutral observation. Evidence output label is always `rule_produced` and
its version is the threshold version used."""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from uuid import uuid4

from app.contracts.evidence import Evidence
from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.threshold_distance import (
    distance_evidence_inputs,
    threshold_distances_for,
)


def build_finding(
    *,
    rule_id: str,
    name: str,
    inputs: RuleInputs,
    triggered: bool,
    reason: str,
    result: str,
    affected_periods: Sequence[date],
    evidence_inputs: Mapping[str, str],
    formula: str,
    source: str,
    filing_or_field: str,
    include_threshold_distances: bool = True,
) -> RiskFinding:
    """Build one structured finding with its Evidence record (FR-5, FR-9).

    Every finding also carries the T10A distance of each figure to its
    configured limit (or the honest `limit_not_set` / no-limit state),
    and the Evidence inputs gain a backing line for each distance, so a
    shown distance number always has its cited inputs. A rule that could
    not be judged at all passes `include_threshold_distances=False`:
    showing a distance for a failed rule could mislead.
    """
    distances = threshold_distances_for(rule_id, inputs) if include_threshold_distances else []
    merged_inputs = dict(evidence_inputs)
    merged_inputs.update(distance_evidence_inputs(distances))
    evidence = Evidence(
        source=source,
        filing_or_field=filing_or_field,
        formula=formula,
        inputs=merged_inputs,
        timestamp=datetime.now(UTC),
        version=inputs.thresholds.version,
        result=result,
        output_label="rule_produced",
    )
    return RiskFinding(
        finding_id=str(uuid4()),
        rule_id=rule_id,
        name=name,
        company_id=inputs.company_id,
        period_end=inputs.period_end,
        label="risk_finding" if triggered else "neutral_observation",
        triggered=triggered,
        threshold_version=inputs.thresholds.version,
        affected_periods=list(affected_periods),
        reason=reason,
        evidence=evidence,
        threshold_distances=distances,
    )


def metric_source(inputs: RuleInputs, *metric_ids: str) -> tuple[str, str]:
    """Return the (source, filing/field) of the first available metric's evidence.

    Falls back to the current statement's provider and filing reference,
    then to a plain M3-metrics reference, so a finding always names where
    its inputs came from even when every metric is unavailable.
    """
    for metric_id in metric_ids:
        result = inputs.metrics.get(metric_id)
        if result is not None:
            return result.evidence.source, result.evidence.filing_or_field
    if inputs.current_statement is not None:
        return (
            inputs.current_statement.provider,
            inputs.current_statement.filing_reference,
        )
    return "M3 metrics", f"metrics for {inputs.company_id}"


def statement_source(inputs: RuleInputs) -> tuple[str, str]:
    """Return the (source, filing/field) of the current statement, or a fallback."""
    if inputs.current_statement is not None:
        return (
            inputs.current_statement.provider,
            inputs.current_statement.filing_reference,
        )
    return "M2 validated statements", f"statements for {inputs.company_id}"


def threshold_input(value: object) -> str:
    """Stringify one threshold for an Evidence inputs map (null stays visible)."""
    return "null (TODO(supervisor))" if value is None else str(value)
