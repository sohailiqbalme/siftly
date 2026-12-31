# m5_peers — build a PeerMetricComparison + its Evidence record (FR-8, FR-9).
"""One builder for every metric, so every comparison is labelled and
evidenced the same way. Evidence output label is always `system_calculated`
and its version is `1.0.0`. The Step 1 contract carries no target-value or
difference field, so both are recorded in the Evidence inputs (spec M5-05).
The minimum-peer threshold is recorded the same way (`threshold:min_peers`,
the M4 threshold-input naming): the `insufficient_peers` reason names that
count, and a number shown to a user needs its evidence backing — without
it, an assistant answer quoting the reason fails the M7 text guard as an
unverified number. An unavailable target's or peer's status/reason is
likewise an input to the comparison, so it is recorded too."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.contracts.evidence import Evidence
from app.contracts.peers import PeerMetricComparison
from app.core.decimal_precision import quantize_decimal
from app.modules.m5_peers.domain.inputs import PeerMetricInputs
from app.modules.m5_peers.domain.peers_config import load_peer_policy

if TYPE_CHECKING:
    from app.modules.m5_peers.domain.comparison import MetricComparisonOutcome


def comparison_version() -> str:
    """Comparison version from config/peers.yaml (AUD-029), never hard-coded."""
    return load_peer_policy().version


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
        "eligible_peer_count": str(outcome.eligible_peer_count),
        "excluded_peer_count": str(outcome.excluded_peer_count),
        "comparison_version": comparison_version(),
        "threshold:min_peers": str(outcome.min_peers),
        "difference": (
            str(outcome.difference) if outcome.difference is not None else "not available"
        ),
        "normalization": outcome.normalization,
        "driver_note": outcome.driver_note,
        "selection_mode": inputs.selection_mode,
    }
    if inputs.cohort_json:
        evidence_inputs["cohort_json"] = inputs.cohort_json
    if target_result is not None and target_result.status != "computed":
        evidence_inputs["target_status"] = target_result.status
        if target_result.reason:
            evidence_inputs["target_reason"] = target_result.reason
    for peer_value in outcome.peer_values:
        evidence_inputs[f"peer.{peer_value.company_id}.value"] = (
            str(peer_value.value) if peer_value.value is not None else peer_value.status
        )
        evidence_inputs[f"peer.{peer_value.company_id}.period_end"] = (
            peer_value.period_end.isoformat() if peer_value.period_end else "none"
        )
        evidence_inputs[f"peer.{peer_value.company_id}.status"] = peer_value.status
        evidence_inputs[f"peer.{peer_value.company_id}.sector"] = peer_value.sector
        evidence_inputs[f"peer.{peer_value.company_id}.unit"] = peer_value.unit
        evidence_inputs[f"peer.{peer_value.company_id}.formula_version"] = (
            peer_value.formula_version
        )
        if peer_value.reason:
            evidence_inputs[f"peer.{peer_value.company_id}.reason"] = peer_value.reason
        if peer_value.flags:
            evidence_inputs[f"peer.{peer_value.company_id}.flags"] = ",".join(peer_value.flags)
    # Documented storage precision (AUD-025): median/range and the
    # Evidence result share the Numeric(38,12) figure exactly.
    peer_median = quantize_decimal(outcome.peer_median) if outcome.peer_median is not None else None
    peer_min = quantize_decimal(outcome.peer_min) if outcome.peer_min is not None else None
    peer_max = quantize_decimal(outcome.peer_max) if outcome.peer_max is not None else None
    evidence = Evidence(
        source=source,
        filing_or_field=filing_or_field,
        formula=COMPARISON_FORMULA,
        inputs=evidence_inputs,
        timestamp=datetime.now(UTC),
        version=comparison_version(),
        result=(str(peer_median) if peer_median is not None else outcome.status),
        output_label="system_calculated",
    )
    return PeerMetricComparison(
        metric_id=inputs.metric_id,
        name=inputs.name,
        target_company_id=inputs.target_company.company_id,
        target_position=outcome.target_position,
        peer_median=peer_median,
        peer_min=peer_min,
        peer_max=peer_max,
        status=outcome.status,
        reason=outcome.reason,
        fiscal_year_mismatch_flagged=outcome.fiscal_year_mismatch_flagged,
        peer_values=list(outcome.peer_values),
        eligible_peer_count=outcome.eligible_peer_count,
        excluded_peer_count=outcome.excluded_peer_count,
        min_peers=outcome.min_peers,
        target_value=outcome.target_value,
        difference_from_median=outcome.difference,
        normalization=outcome.normalization,
        driver_note=outcome.driver_note,
        evidence=evidence,
    )
