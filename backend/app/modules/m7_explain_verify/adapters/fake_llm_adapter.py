"""Deterministic fake LLM adapter for tests (FR-11, M7-01).

The only LLM implementation in this step. It builds its draft from the
Evidence in the prompt, copying evidence result strings verbatim — it
calculates nothing, invents nothing, and never calls a network. A test
may pass a `draft_override` to feed the verifier a chosen draft (for
example a tampered number) without touching production code.
"""

from decimal import Decimal, InvalidOperation

from app.contracts.assistant import ExplanationStatement, LlmCallRecord
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    LlmAdapter,
    LlmDraft,
    LlmPrompt,
)


def _is_decimal(text: str) -> bool:
    """Return True when `text` parses as a Decimal number."""
    try:
        Decimal(text)
    except InvalidOperation:
        return False
    return True


def _prompt_words(prompt: LlmPrompt) -> list[str]:
    """All prompt text the fake adapter counts as input tokens."""
    parts = [prompt.subject, prompt.question or ""]
    parts.extend(record.result for record in prompt.evidence)
    parts.extend(finding.reason for finding in prompt.findings)
    return " ".join(parts).split()


def _draft_words(draft: LlmDraft) -> list[str]:
    """All draft text the fake adapter counts as output tokens."""
    return " ".join(statement.text for statement in draft.statements).split()


class FakeLlmAdapter:
    """A stand-in for the LLM. Deterministic, offline, evidence-faithful."""

    model_name = "fake-llm-adapter"
    model_version = "1.0.0"

    def __init__(self, draft_override: LlmDraft | None = None) -> None:
        self._draft_override = draft_override

    def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
        """Return the override draft, or a draft built from the evidence."""
        del deadline_seconds  # deterministic and instant; no budget to bound
        if self._draft_override is not None:
            return self._draft_override
        # No subject in the text: a subject may carry a numeric company
        # id, which the verifier's displayed-text guard would block as
        # an unverified number in a plain statement.
        statements = [
            ExplanationStatement(kind="plain", text="Here is what the verified figures show.")
        ]
        for finding in prompt.findings:
            statements.append(
                ExplanationStatement(
                    kind="evaluative",
                    text=f"Finding {finding.rule_id}: {finding.reason}",
                    finding_id=finding.finding_id,
                    label=finding.label,
                )
            )
        for index, record in enumerate(prompt.evidence):
            if _is_decimal(record.result):
                statements.append(
                    ExplanationStatement(
                        kind="number",
                        text=f"The recorded value is {record.result}.",
                        value=record.result,
                        evidence_index=index,
                    )
                )
        return LlmDraft(statements=statements)

    def describe_call(
        self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
    ) -> LlmCallRecord:
        """The fake adapter's declared call values (NFR-9).

        Tokens are the deterministic word count of prompt plus draft;
        the fake costs nothing, so the estimated cost is zero.
        """
        tokens = len(_prompt_words(prompt)) + len(_draft_words(draft))
        return LlmCallRecord(
            model_name=self.model_name,
            model_version=self.model_version,
            tokens_used=tokens,
            response_ms=response_ms,
            estimated_cost=Decimal("0"),
        )


assert isinstance(FakeLlmAdapter(), LlmAdapter)
