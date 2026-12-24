"""LLM adapter interface (FR-11, M7-01).

The LLM sits behind this interface so a provider can be added or swapped
without touching the verifier. An adapter receives only verified numbers
and the user's question — never the database, never an external source,
never personal data — and returns a draft of typed statements for the
verifier to check.

Current providers (free tiers, config/providers.yaml): Gemini primary,
Groq backup, behind a failover adapter, plus an optional `local`
provider (any OpenAI-compatible server the user runs; settings in
config/llm.yaml, loopback-only by default, off by default). Disclosure: Gemini's free tier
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
class EvidenceContext:
    """Display context for one Evidence record in the fact pack.

    The Evidence contract carries provenance but not the metric's name,
    period, unit or currency, so the caller that assembled the evidence
    supplies them alongside, aligned by index with `LlmPrompt.evidence`.
    An empty field means "not available" and is rendered as such in the
    fact pack — never guessed. ``as_of`` is the filing/period date the
    figure is as of (never the calculation timestamp, which the fact
    pack labels ``calculated_at`` separately). ``metric_id`` is never
    rendered into the fact pack (codes stay out of reader text); it
    drives the plain display form (signed growth, score out of nine)
    and the verifier's unit/currency/metric trace.
    """

    metric_id: str = ""
    metric_name: str = ""
    period: str = ""
    unit: str = ""
    currency: str = ""
    as_of: str = ""
    period_type: str = ""
    issuer: str = ""


@dataclass(frozen=True)
class LlmPrompt:
    """What the LLM is allowed to see: verified evidence and a question.

    `language` is the explicit answer language ("en" or "ur") chosen by
    the caller/user; it is never inferred from the question's script
    alone when set. `evidence_context` aligns by index with `evidence`.
    """

    subject: str
    question: str | None = None
    evidence: list[Evidence] = field(default_factory=list)
    findings: list[RiskFinding] = field(default_factory=list)
    language: str | None = None
    evidence_context: list[EvidenceContext] = field(default_factory=list)
    # Deterministic corrections/notes (false premise, missing data,
    # applicability, conflict) that must survive verbatim in the final
    # answer; M7 re-adds and re-verifies any the model omits.
    required_notes: tuple[str, ...] = ()


class LlmProviderError(Exception):
    """One provider attempt failed; fail over or fall back, never guess.

    Carries only the provider name and a short reason category (for
    example ``http_429``, ``timeout``, ``invalid_schema``), plus the
    immutable per-attempt details for the NFR-9 log when known. It
    never carries the API key, the prompt, or the provider response
    body. Token counts are attached when the provider reported usage
    before the failure (for example a schema-invalid reply), so usage
    is still recorded.
    """

    def __init__(
        self,
        provider: str,
        reason: str,
        status_code: int | None = None,
        *,
        input_tokens: int = 0,
        output_tokens: int = 0,
        details: tuple["LlmCallDetail", ...] = (),
    ) -> None:
        super().__init__(f"{provider}: {reason}")
        self.provider = provider
        self.reason = reason
        self.status_code = status_code
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.details = details


@dataclass(frozen=True)
class LlmDraft:
    """A generated explanation as typed statements, ready for verification.

    `details` is the immutable tuple of per-attempt NFR-9 records that
    produced this draft (including failed attempts before a failover
    success). Attempt state travels with the returned draft, never in
    shared mutable adapter attributes, so a cached adapter is safe
    under concurrent requests.
    """

    statements: list[ExplanationStatement] = field(default_factory=list)
    details: tuple["LlmCallDetail", ...] = ()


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

    def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
        """Generate a draft explanation for `prompt` (no side effects).

        `deadline_seconds` is the remaining total time budget for this
        attempt; the adapter bounds its own timeout by it. Raises
        `LlmProviderError` when the provider cannot answer; the caller
        fails over or uses the deterministic fallback.
        """
        ...

    def describe_call(
        self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
    ) -> LlmCallRecord:
        """Build the NFR-9 call record for one `explain` call."""
        ...
