# m6_evidence — provenance completeness check for report figures (FR-9).

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import get_args

from app.contracts.evidence import WITHHELD_INPUT_VALUE, Evidence, OutputLabel
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison, PeerMetricComparison
from app.contracts.report import ProvenanceGap
from app.contracts.risk import RiskFinding
from app.core.decimal_precision import ROUNDING_MODE
from app.modules.m6_evidence.domain.figure_ids import (
    finding_figure_id,
    metric_figure_id,
    peer_figure_id,
)

_EVIDENCE_TEXT_FIELDS = ("source", "filing_or_field", "formula", "version", "result")

# The only Evidence contract version this checker understands. A record
# stamped with any other version is not silently trusted: its fields
# may not mean what this code thinks they mean, so it is a gap until
# the checker is taught that version (AUD-048, fail closed).
_SUPPORTED_CONTRACT_VERSIONS = frozenset({"1.0.0"})

_OUTPUT_LABELS = frozenset(get_args(OutputLabel))

# Stored figures carry NUMERIC(38,12) precision (RM-04). Evidence
# records the exact computed result, so the two are compared at that
# precision: "0.12" vs "0.120000000000" and "0.1111111111..." vs "0.111111" are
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
        return evidence_value.quantize(_STORED_SCALE, rounding=ROUNDING_MODE) == (
            expected_value.quantize(_STORED_SCALE, rounding=ROUNDING_MODE)
        )
    except InvalidOperation:
        # Numbers too extreme to quantize at the stored precision (more
        # significant digits than the decimal context holds): not a match.
        return False


def _timestamp_gap(timestamp: object) -> str | None:
    """Gap reason when `timestamp` is not a timezone-aware UTC datetime.

    The Evidence contract normalises timestamps to UTC, so a naive
    datetime, a non-UTC offset, or a non-datetime can only be a
    corrupted or validation-bypassing record (AUD-048).
    """
    if not isinstance(timestamp, datetime):
        return "evidence field 'timestamp' is not a datetime"
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        return "evidence field 'timestamp' is not timezone-aware"
    if timestamp.utcoffset() != timedelta(0):
        return "evidence field 'timestamp' is not in UTC"
    return None


def _inputs_gap(inputs: object) -> str | None:
    """Gap reason when `inputs` is not a clean name-to-string map.

    An empty map is allowed: some honestly-unavailable figures record
    no inputs, and completeness of the figure itself is judged by the
    result match. What is never allowed is a malformed map — blank or
    non-string names, non-string values — or a numeric raw close under
    a `share_price` key, which must carry the withheld marker (D99).
    Keys are checked in sorted order so the reported gap is
    deterministic.
    """
    if not isinstance(inputs, dict):
        return "evidence field 'inputs' is not a map"
    for key in sorted(inputs, key=str):
        value = inputs[key]
        if not isinstance(key, str) or not key.strip():
            return "evidence inputs contain an empty input name"
        if not isinstance(value, str):
            return f"evidence input '{key}' is not a string"
        if (key == "share_price" or key.endswith(".share_price")) and (
            value != WITHHELD_INPUT_VALUE
        ):
            return f"evidence input '{key}' must be withheld, not a raw price"
    return None


def check_evidence(evidence: Evidence | None, *, expected_result: str | None) -> str | None:
    """Check one Evidence record; return a gap reason, or None when complete.

    A record is complete when it is present, every required text field is
    non-empty, its timestamp is a timezone-aware UTC datetime, its
    inputs form a clean name-to-string map with no raw close, its
    output label is a known FR-9 classification, its contract version
    is one this checker understands (AUD-048), and — where the
    producing module defines one — its result matches the figure's
    displayed value at the stored precision (see `_results_match`).
    Findings carry no value match: their result is the rule's free-text
    result.

    The contract already enforces most of this at construction; the
    check re-verifies because stored or copied records can bypass
    construction (`model_copy`, direct row reconstruction), and a
    provenance gap must be listed, never silently trusted.
    """
    if evidence is None:
        return "evidence missing"
    for field in _EVIDENCE_TEXT_FIELDS:
        if not str(getattr(evidence, field)).strip():
            return f"evidence field '{field}' is empty"
    timestamp_gap = _timestamp_gap(evidence.timestamp)
    if timestamp_gap is not None:
        return timestamp_gap
    inputs_gap = _inputs_gap(evidence.inputs)
    if inputs_gap is not None:
        return inputs_gap
    if evidence.output_label not in _OUTPUT_LABELS:
        return f"evidence output_label '{evidence.output_label}' is not a known label"
    if not str(evidence.contract_version).strip():
        return "evidence field 'contract_version' is empty"
    if evidence.contract_version not in _SUPPORTED_CONTRACT_VERSIONS:
        return f"evidence contract_version '{evidence.contract_version}' is not a supported version"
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
