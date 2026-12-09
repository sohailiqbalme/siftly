"""Assemble a verified explanation from a checked draft (FR-11, M7-02, M7-03).

When every claim is supported, the answer is the supported statements
joined in order (a supported causal claim is prefixed "Hypothesis: " so
it is marked clearly). When any claim is blocked, the whole answer is
the deterministic fallback text — the blocked claims stay recorded in
`claims` but none of their text is displayed.
"""

from datetime import UTC, datetime

from app.contracts.assistant import (
    ClaimCheckResult,
    ExplanationStatement,
    VerifiedExplanation,
)
from app.contracts.evidence import Evidence

HYPOTHESIS_PREFIX = "Hypothesis: "


def _display_text(statement: ExplanationStatement) -> str:
    """The text shown for a supported statement (hypotheses marked)."""
    if statement.kind == "causal":
        return f"{HYPOTHESIS_PREFIX}{statement.text}"
    return statement.text


def assemble_explanation(
    statements: list[ExplanationStatement],
    checks: list[ClaimCheckResult],
    evidence: list[Evidence],
    fallback_text: str,
) -> VerifiedExplanation:
    """Build the final explanation: verified text, or the fallback."""
    if len(statements) != len(checks):
        raise ValueError("Statements and claim checks must line up one-to-one")
    if not statements or any(not check.supported for check in checks):
        return VerifiedExplanation(
            answer_text=fallback_text,
            mode="deterministic_fallback",
            claims=checks,
            cited_evidence=list(evidence),
            generated_at=datetime.now(UTC),
        )
    answer = " ".join(
        _display_text(statement) for statement in statements
    )
    return VerifiedExplanation(
        answer_text=answer,
        mode="llm_verified",
        claims=checks,
        cited_evidence=list(evidence),
        generated_at=datetime.now(UTC),
    )
