# m6_evidence — provenance completeness check for report figures (FR-9).

from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison, PeerMetricComparison
from app.contracts.report import ProvenanceGap
from app.contracts.risk import RiskFinding
from app.modules.m6_evidence.domain.figure_ids import (
    finding_figure_id,
    metric_figure_id,
    peer_figure_id,
)

_EVIDENCE_TEXT_FIELDS = ("source", "filing_or_field", "formula", "version", "result")

# Stored figures carry NUMERIC(20,6) precision (Step 1 decision). Evidence
# records the exact computed result, so the two are compared at that
# precision: "0.12" vs "0.120000" and "0.1111111111..." vs "0.111111" are
# the same stored figure. Anything further apart is a real mismatch.
_STORED_SCALE = Decimal("0.000001")


def _results_match(evidence_result: str, expected_result: str) -> bool:
    """Compare two result strings as values at the stored precision."""
    try:
        evidence_value = Decimal(evidence_result)
        expected_value = Decimal(expected_result)
    except InvalidOperation:
        # Not numbers (for example a status string): exact match only.
        return evidence_result == expected_result
    try:
        return evidence_value.quantize(_STORED_SCALE, rounding=ROUND_HALF_UP) == (
            expected_value.quantize(_STORED_SCALE, rounding=ROUND_HALF_UP)
        )
    except InvalidOperation:
        # Numbers too extreme to quantize at the stored precision (more
        # significant digits than the decimal context holds): not a match.
        return False


def check_evidence(evidence: Evidence | None, *, expected_result: str | None) -> str | None:
    """Check one Evidence record; return a gap reason, or None when complete.

    A record is complete when it is present, every required text field is
    non-empty, and — where the producing module defines one — its result
    matches the figure's displayed value at the stored precision (see
    `_results_match`). Findings carry no value match: their result is the
    rule's free-text result.
    """
    if evidence is None:
        return "evidence missing"
    for field in _EVIDENCE_TEXT_FIELDS:
        if not str(getattr(evidence, field)).strip():
            return f"evidence field '{field}' is empty"
    if expected_result is not None and not _results_match(evidence.result, expected_result):
        return (
            f"evidence result '{evidence.result}' "
            f"does not match the figure value '{expected_result}'"
        )
    return None


def _metric_expected_result(result: MetricResult) -> str:
    """Return the result a metric's Evidence must carry (M6-03)."""
    if result.status == "computed" and result.value is not None:
        return str(result.value)
    return result.status


def _peer_expected_result(comparison: PeerMetricComparison) -> str:
    """Return the result a peer comparison's Evidence must carry (M6-03)."""
    if comparison.peer_median is not None:
        return str(comparison.peer_median)
    return comparison.status


def collect_provenance_gaps(
    metrics: Sequence[MetricResult],
    findings: Sequence[RiskFinding],
    comparison: PeerComparison | None,
) -> list[ProvenanceGap]:
    """List every significant figure whose provenance is missing or incomplete.

    Figures are checked in deterministic order: metrics by metric id then
    period end, findings by rule id, peer comparisons by metric id. A gap
    is listed, never silently filled in.
    """
    gaps: list[ProvenanceGap] = []
    for result in sorted(metrics, key=lambda row: (row.metric_id, row.period_end)):
        reason = check_evidence(result.evidence, expected_result=_metric_expected_result(result))
        if reason is not None:
            gaps.append(
                ProvenanceGap(
                    figure_id=metric_figure_id(result.metric_id, result.period_end),
                    reason=reason,
                )
            )
    for finding in sorted(findings, key=lambda row: row.rule_id):
        reason = check_evidence(finding.evidence, expected_result=None)
        if reason is not None:
            gaps.append(ProvenanceGap(figure_id=finding_figure_id(finding.rule_id), reason=reason))
    if comparison is not None:
        for metric in sorted(comparison.comparisons, key=lambda row: row.metric_id):
            reason = check_evidence(metric.evidence, expected_result=_peer_expected_result(metric))
            if reason is not None:
                gaps.append(
                    ProvenanceGap(figure_id=peer_figure_id(metric.metric_id), reason=reason)
                )
    return gaps
