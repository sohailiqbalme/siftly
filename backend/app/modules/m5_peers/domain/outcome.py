# m5_peers — build a PeerMetricComparison + its Evidence record (FR-8, FR-9).
"""One builder for every metric, so every comparison is labelled and
evidenced the same way. Evidence output label is always `system_calculated`
and its version is `1.0.0`. The Step 1 contract carries no target-value or
difference field, so both are recorded in the Evidence inputs (spec M5-05)."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.contracts.evidence import Evidence
from app.contracts.peers import PeerMetricComparison
from app.modules.m5_peers.domain.inputs import PeerMetricInputs

if TYPE_CHECKING:
    from app.modules.m5_peers.domain.comparison import MetricComparisonOutcome

COMPARISON_VERSION = "1.0.0"
COMPARISON_FORMULA = "median and range of peer values (FR-8)"


def build_metric_comparison(
    inputs: PeerMetricInputs, outcome: "MetricComparisonOutcome"
) -> PeerMetricComparison:
    """Build one structured metric comparison with its Evidence record."""
    target_result = inputs.target_result
    if target_result is not None:
        source = target_result.evidence.source
        filing_or_field = target_result.evidence.filing_or_field
    else:
        source = "M3 metrics"
        filing_or_field = f"metrics for {inputs.target_company.company_id}"
    evidence_inputs: dict[str, str] = {
        "target_value": (
            str(outcome.target_value) if outcome.target_value is not None else "not available"
        ),
        "target_period_end": (
            target_result.period_end.isoformat() if target_result is not None else "none"
        ),
        "target_fiscal_year_end_month": str(inputs.target_company.fiscal_year_end_month),
        "target_price_date": (
            inputs.target_price_date.isoformat() if inputs.target_price_date else "none"
        ),
        "peer_count": str(len(inputs.peers)),
        "difference": (
            str(outcome.difference) if outcome.difference is not None else "not available"
        ),
    }
    for peer_value in outcome.peer_values:
        evidence_inputs[f"peer.{peer_value.company_id}.value"] = (
            str(peer_value.value) if peer_value.value is not None else peer_value.status
        )
        evidence_inputs[f"peer.{peer_value.company_id}.period_end"] = (
            peer_value.period_end.isoformat()
        )
    evidence = Evidence(
        source=source,
        filing_or_field=filing_or_field,
        formula=COMPARISON_FORMULA,
        inputs=evidence_inputs,
        timestamp=datetime.now(UTC),
        version=COMPARISON_VERSION,
        result=(str(outcome.peer_median) if outcome.peer_median is not None else outcome.status),
        output_label="system_calculated",
    )
    return PeerMetricComparison(
        metric_id=inputs.metric_id,
        name=inputs.name,
        target_company_id=inputs.target_company.company_id,
        target_position=outcome.target_position,  # type: ignore[arg-type]
        peer_median=outcome.peer_median,
        peer_min=outcome.peer_min,
        peer_max=outcome.peer_max,
        status=outcome.status,  # type: ignore[arg-type]
        reason=outcome.reason,
        fiscal_year_mismatch_flagged=outcome.fiscal_year_mismatch_flagged,
        peer_values=list(outcome.peer_values),
        evidence=evidence,
    )
