"""LLM adapter interface (FR-11, M7-01).

The LLM sits behind this interface so a provider can be added or swapped
without touching the verifier. An adapter receives only verified numbers
and the user's question — never the database, never an external source,
never personal data — and returns a draft of typed statements for the
verifier to check.

Current providers (free tiers, config/providers.yaml): Gemini primary,
Groq backup, behind a failover adapter. Disclosure: Gemini's free tier
uses submitted content to improve Google products and human review is
possible, which is why only verified public figures and the question are
ever sent. No keys configured, or every provider down, means the
deterministic fallback answers — never a fake draft dressed as an LLM.
Paid adoption later = one new adapter class here plus config; the
verifier and contracts do not change. See adapters/README.md.
"""

from dataclasses import dataclass, field
from decimal import Decimal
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


class LlmProviderError(Exception):
    """One provider attempt failed; fail over or fall back, never guess.

    Carries only the provider name and a short reason category (for
    example ``http_429``, ``timeout``, ``invalid_schema``). It never
    carries the API key, the prompt, or the provider response body.
    """

    def __init__(self, provider: str, reason: str, status_code: int | None = None) -> None:
        super().__init__(f"{provider}: {reason}")
        self.provider = provider
        self.reason = reason
        self.status_code = status_code


@dataclass(frozen=True)
class LlmCallDetail:
    """NFR-9 detail for one provider attempt, beyond `LlmCallRecord`.

    The shared contract record has no provider or shadow-cost fields, so
    real adapters expose their attempts in this m7-local shape and the
    call log writes one line per attempt: provider, model, input/output
    tokens, latency, cost 0 on the free tiers, plus the shadow cost the
    same tokens would have cost on paid tiers (config price table).
    """

    provider: str
    model_name: str
    model_version: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    shadow_cost_usd: Decimal = Decimal("0")
    shadow_price_version: str = ""
    error: str | None = None

    @property
    def tokens_used(self) -> int:
        """Total tokens for the attempt (input plus output)."""
        return self.input_tokens + self.output_tokens


@runtime_checkable
class LlmAdapter(Protocol):
    """An LLM that explains validated results. Implementations only."""

    model_name: str
    model_version: str

    def explain(self, prompt: LlmPrompt) -> LlmDraft:
        """Generate a draft explanation for `prompt` (no side effects).

        Raises `LlmProviderError` when the provider cannot answer; the
        caller fails over or uses the deterministic fallback.
        """
        ...

    def describe_call(
        self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
    ) -> LlmCallRecord:
        """Build the NFR-9 call record for one `explain` call."""
        ...
