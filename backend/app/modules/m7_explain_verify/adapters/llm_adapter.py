"""LLM adapter interface (FR-11, M7-01).

The LLM sits behind this interface so the provider (TBD, ADR-0006) can
be added later without touching the verifier. An adapter receives only
verified numbers and the user's question — never the database and never
an external source — and returns a draft of typed statements for the
verifier to check.
"""

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from app.contracts.assistant import ExplanationStatement, LlmCallRecord
from app.contracts.evidence import Evidence
from app.contracts.risk import RiskFinding


@dataclass(frozen=True)
class LlmPrompt:
    """What the LLM is allowed to see: verified evidence and a question."""

    subject: str
    question: str | None = None
    evidence: list[Evidence] = field(default_factory=list)
    findings: list[RiskFinding] = field(default_factory=list)


@dataclass(frozen=True)
class LlmDraft:
    """A generated explanation as typed statements, ready for verification."""

    statements: list[ExplanationStatement] = field(default_factory=list)


@runtime_checkable
class LlmAdapter(Protocol):
    """An LLM that explains validated results. Implementations only."""

    model_name: str
    model_version: str

    def explain(self, prompt: LlmPrompt) -> LlmDraft:
        """Generate a draft explanation for `prompt` (no side effects)."""
        ...

    def describe_call(
        self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
    ) -> LlmCallRecord:
        """Build the NFR-9 call record for one `explain` call."""
        ...
