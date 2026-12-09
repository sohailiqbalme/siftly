"""Deterministic cited-answer drafts (FR-12, M8-02).

Each builder turns loaded, validated results into a draft of typed
`ExplanationStatement`s for M7's `verify_statements` — the same rule
the fake LLM adapter follows: copy Evidence result strings verbatim,
calculate nothing, invent nothing. A number statement is only ever
built from an Evidence result it will be checked against, so a draft
that passes verification shows exactly the numbers its evidence
supports.

The peer range (min to max) has no Evidence result string of its own —
M5's comparison evidence result is the peer median — so the builder
checks the range deterministically against the peer values before
displaying it: a range that does not equal the min/max of the peer
values makes that metric not comparable, never a shown number.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerMetricComparison
from app.contracts.risk import RiskFinding
from app.modules.m8_assistant.domain import templates


@dataclass(frozen=True)
class CitedDraft:
    """A draft plus the evidence and findings its claims check against."""

    statements: list[ExplanationStatement]
    evidence: list[Evidence]
    findings: list[RiskFinding] = field(default_factory=list)


def _is_decimal(text: str) -> bool:
    """Return True when `text` parses as a Decimal number."""
    try:
        Decimal(text)
    except InvalidOperation:
        return False
    return True


def merge_drafts(*drafts: CitedDraft) -> CitedDraft:
    """Concatenate drafts, shifting number-statement evidence indices to the merged list."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    findings: list[RiskFinding] = []
    for draft in drafts:
        offset = len(evidence)
        for statement in draft.statements:
            if statement.kind == "number" and statement.evidence_index is not None:
                statements.append(
                    statement.model_copy(
                        update={"evidence_index": statement.evidence_index + offset}
                    )
                )
            else:
                statements.append(statement)
        evidence.extend(draft.evidence)
        findings.extend(draft.findings)
    return CitedDraft(statements=statements, evidence=evidence, findings=findings)


def draft_for_note(text: str) -> CitedDraft:
    """One plain (no-claim) statement, e.g. a "no result" note for the answer.

    Plain statements carry no number or finding claim, so verification
    passes them through unchanged — the note is part of the verified
    draft, never text appended to the answer after verification.
    """
    return CitedDraft(statements=[ExplanationStatement(kind="plain", text=text)], evidence=[])


def draft_for_metrics(language: str, results: list[MetricResult]) -> CitedDraft:
    """One cited line per metric: a number claim when computed, plain text when not."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    for result in results:
        index = len(evidence)
        evidence.append(result.evidence)
        text = templates.metric_line(language, result)
        if result.status == "computed":
            statements.append(
                ExplanationStatement(
                    kind="number",
                    text=text,
                    value=result.evidence.result,
                    evidence_index=index,
                )
            )
        else:
            statements.append(ExplanationStatement(kind="plain", text=text))
    return CitedDraft(statements=statements, evidence=evidence)


def draft_for_definitions(language: str, results: list[MetricResult]) -> CitedDraft:
    """One definition line per metric, from its Evidence formula (no number claim)."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    for result in results:
        evidence.append(result.evidence)
        statements.append(
            ExplanationStatement(
                kind="plain",
                text=templates.definition_line(
                    language, result.name, result.metric_id, result.evidence.formula
                ),
            )
        )
    return CitedDraft(statements=statements, evidence=evidence)


def draft_for_findings(language: str, findings: list[RiskFinding]) -> CitedDraft:
    """One evaluative claim per finding, plus a number claim when its result is decimal."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    for finding in findings:
        index = len(evidence)
        evidence.append(finding.evidence)
        statements.append(
            ExplanationStatement(
                kind="evaluative",
                text=templates.finding_line(language, finding),
                finding_id=finding.finding_id,
                label=finding.label,
            )
        )
        if _is_decimal(finding.evidence.result):
            statements.append(
                ExplanationStatement(
                    kind="number",
                    text=templates.recorded_value_text(language, finding.evidence.result),
                    value=finding.evidence.result,
                    evidence_index=index,
                )
            )
    return CitedDraft(statements=statements, evidence=evidence, findings=list(findings))


def _range_matches_peer_values(comparison: PeerMetricComparison) -> bool:
    """Return True when the stored range equals the min/max of the peer values."""
    values = [
        peer.value
        for peer in comparison.peer_values
        if peer.status == "comparable" and peer.value is not None
    ]
    if not values:
        return False
    return min(values) == comparison.peer_min and max(values) == comparison.peer_max


def draft_for_comparison(
    language: str,
    comparisons: list[PeerMetricComparison],
    target_results: dict[str, MetricResult],
) -> CitedDraft:
    """One cited line per compared metric: target value + peer median, both verified.

    The target value is checked against the target metric's Evidence and
    the peer median against the comparison Evidence (whose result is the
    median). The range is checked deterministically against the peer
    values first; a mismatch makes the metric not comparable.
    """
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    for comparison in comparisons:
        target = target_results.get(comparison.metric_id)
        if (
            comparison.status != "comparable"
            or comparison.peer_median is None
            or target is None
            or target.status != "computed"
            or not _range_matches_peer_values(comparison)
        ):
            if comparison.status != "comparable":
                reason = comparison.reason
            elif target is None:
                reason = "no target value is available for this metric"
            elif target.status != "computed":
                reason = target.reason
            else:
                reason = "the peer range does not match the peer values"
            statements.append(
                ExplanationStatement(
                    kind="plain",
                    text=templates.comparison_unavailable_text(
                        language, comparison.name, comparison.metric_id, reason
                    ),
                )
            )
            evidence.append(comparison.evidence)
            continue
        target_index = len(evidence)
        evidence.append(target.evidence)
        comparison_index = len(evidence)
        evidence.append(comparison.evidence)
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.comparison_line(language, comparison, target),
                value=target.evidence.result,
                evidence_index=target_index,
            )
        )
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.recorded_value_text(language, str(comparison.peer_median)),
                value=str(comparison.peer_median),
                evidence_index=comparison_index,
            )
        )
    return CitedDraft(statements=statements, evidence=evidence)
