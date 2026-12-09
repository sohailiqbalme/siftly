"""Deterministic claim verifier (FR-11, M7-02).

Plain code, never a model. Every statement in a generated draft is
checked against the Evidence (and, for evaluative statements, the
findings) it is given. An unsupported claim is blocked: the returned
`ClaimCheckResult` carries `supported=False` and a reason, and the
caller removes the statement from the displayed answer.
"""

from app.contracts.assistant import ClaimCheckResult, ExplanationStatement
from app.contracts.evidence import Evidence
from app.contracts.risk import RiskFinding
from app.modules.m7_explain_verify.domain.number_match import (
    values_match_at_stored_precision,
)


def _check_number(statement: ExplanationStatement, evidence: list[Evidence]) -> ClaimCheckResult:
    """A number claim needs an in-range Evidence result that matches it."""
    index = statement.evidence_index
    if index is None or statement.value is None:
        # No assert: the contract validator normally guarantees both, but
        # under `python -O` an assert would vanish and a bad draft would
        # crash the check instead of being blocked.
        return ClaimCheckResult(
            claim_text=statement.text,
            supported=False,
            reason="number statement has no value or evidence index",
        )
    if index < 0 or index >= len(evidence):
        return ClaimCheckResult(
            claim_text=statement.text,
            supported=False,
            reason=f"no evidence at index {index}",
        )
    record = evidence[index]
    if not values_match_at_stored_precision(statement.value, record.result):
        return ClaimCheckResult(
            claim_text=statement.text,
            supported=False,
            supporting_evidence_index=index,
            reason="value does not match the evidence result",
        )
    return ClaimCheckResult(
        claim_text=statement.text,
        supported=True,
        supporting_evidence_index=index,
    )


def _check_evaluative(
    statement: ExplanationStatement, findings: list[RiskFinding]
) -> ClaimCheckResult:
    """An evaluative claim needs a finding with the claimed id and label."""
    if statement.finding_id is None or statement.label is None:
        # No assert: the contract validator normally guarantees both, but
        # under `python -O` an assert would vanish and a bad draft would
        # crash the check instead of being blocked.
        return ClaimCheckResult(
            claim_text=statement.text,
            supported=False,
            reason="evaluative statement has no finding id or label",
        )
    for finding in findings:
        if finding.finding_id == statement.finding_id:
            if finding.label == statement.label:
                return ClaimCheckResult(claim_text=statement.text, supported=True)
            return ClaimCheckResult(
                claim_text=statement.text,
                supported=False,
                reason="finding label does not match the claim",
            )
    return ClaimCheckResult(
        claim_text=statement.text,
        supported=False,
        reason=f"no finding {statement.finding_id} in the evidence",
    )


def _check_causal(statement: ExplanationStatement) -> ClaimCheckResult:
    """A causal claim is supported only when flagged as a hypothesis."""
    if not statement.hypothesis:
        return ClaimCheckResult(
            claim_text=statement.text,
            supported=False,
            reason="causal claim beyond the evidence is not marked as a hypothesis",
        )
    return ClaimCheckResult(claim_text=statement.text, supported=True)


def verify_statements(
    statements: list[ExplanationStatement],
    evidence: list[Evidence],
    findings: list[RiskFinding] | None = None,
) -> list[ClaimCheckResult]:
    """Verify every statement in a draft, in order, one result each."""
    chosen_findings = list(findings) if findings is not None else []
    checks: list[ClaimCheckResult] = []
    for statement in statements:
        if statement.kind == "number":
            checks.append(_check_number(statement, evidence))
        elif statement.kind == "evaluative":
            checks.append(_check_evaluative(statement, chosen_findings))
        elif statement.kind == "causal":
            checks.append(_check_causal(statement))
        else:
            checks.append(ClaimCheckResult(claim_text=statement.text, supported=True))
    return checks
