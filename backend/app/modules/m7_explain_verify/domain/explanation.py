"""Assemble a verified explanation from a checked draft (FR-11, M7-02, M7-03).

When every claim is supported, the answer is the supported statements
joined in order (a supported causal claim is prefixed "Hypothesis: " so
it is marked clearly). When any claim is blocked, the whole answer is
the deterministic fallback text — the blocked claims stay recorded in
`claims` but none of their text is displayed.

`cited_evidence` in verified mode is exactly the evidence that
supports a supported check (deduplicated, in check order) — never the
whole evidence list the draft was given, so a citation always backs a
displayed claim. In fallback mode it is exactly the evidence the
deterministic fallback text was built from (`fallback_cited`), so
fallback figures keep their provenance too.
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
    fallback_cited: list[Evidence] | None = None,
) -> VerifiedExplanation:
    """Build the final explanation: verified text, or the fallback."""
    if len(statements) != len(checks):
        raise ValueError("Statements and claim checks must line up one-to-one")
    cited: list[Evidence] = []
    for check in checks:
        index = check.supporting_evidence_index
        if check.supported and index is not None and 0 <= index < len(evidence):
            if evidence[index] not in cited:
                cited.append(evidence[index])
    if not statements or any(not check.supported for check in checks):
        return VerifiedExplanation(
            answer_text=fallback_text,
            mode="deterministic_fallback",
            claims=checks,
            cited_evidence=list(fallback_cited) if fallback_cited else [],
            generated_at=datetime.now(UTC),
        )
    answer = " ".join(_display_text(statement) for statement in statements)
    return VerifiedExplanation(
        answer_text=answer,
        mode="llm_verified",
        claims=checks,
        cited_evidence=cited,
        generated_at=datetime.now(UTC),
    )
