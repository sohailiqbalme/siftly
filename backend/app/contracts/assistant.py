"""Explanation, claim verifier, and assistant contracts (FR-11, FR-12, FR-13, M7/M8)."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.contracts.evidence import Evidence
from app.contracts.risk import FindingLabel
from app.contracts.value_types import STRICT_FROZEN_CONFIG, StrictDecimal, UtcDatetime

# FR-14 notice (D34): the shared translatable string every explanation
# carries so Step 11 renders it on report and assistant screens. The text
# itself lives in packages/i18n (app.educationalNotice, en + ur); the
# backend only names the key, never duplicates the wording.
EDUCATIONAL_NOTICE_KEY = "app.educationalNotice"

StatementKind = Literal["number", "evaluative", "causal", "plain"]

AssistantLanguage = Literal["en", "ur"]
InputMethod = Literal["typed", "spoken"]


class ExplanationStatement(BaseModel):
    """One statement in a generated explanation draft (FR-11, M7).

    The verifier checks each kind against its supporting evidence:
    a `number` statement must match an Evidence result, an `evaluative`
    statement must match a finding's label, a `causal` statement must be
    flagged as a hypothesis, and a `plain` statement carries no claim.
    """

    model_config = STRICT_FROZEN_CONFIG

    kind: StatementKind
    # Generous caps: a statement is one sentence of an explanation, so
    # these bound nested verify payloads without rejecting real drafts.
    text: str = Field(min_length=1, max_length=10_000)
    value: str | None = Field(default=None, max_length=1_000)
    evidence_index: int | None = None
    finding_id: str | None = Field(default=None, max_length=256)
    label: FindingLabel | None = None
    hypothesis: bool = False

    @model_validator(mode="after")
    def validate_kind_fields(self) -> "ExplanationStatement":
        """Each kind carries exactly the fields its check needs."""
        if self.kind == "number":
            if self.value is None or self.evidence_index is None:
                raise ValueError("A number statement needs a value and an evidence_index")
        if self.kind == "evaluative":
            if self.finding_id is None or self.label is None:
                raise ValueError("An evaluative statement needs a finding_id and a label")
        return self


class LlmCallRecord(BaseModel):
    """NFR-9 log record for one LLM call (FR-11, M7).

    With the fake adapter the values are the fake adapter's declared
    values (model `fake-llm-adapter`, cost zero); real values come with
    the real provider. No cost number is invented.
    """

    model_config = STRICT_FROZEN_CONFIG

    model_name: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    tokens_used: int = Field(ge=0)
    response_ms: float = Field(ge=0)
    estimated_cost: StrictDecimal
    currency: str = Field(default="USD", min_length=1)


class ClaimCheckResult(BaseModel):
    """Verification outcome for one numerical or evaluative claim (FR-11, M7)."""

    model_config = STRICT_FROZEN_CONFIG

    claim_text: str = Field(min_length=1, max_length=10_000)
    supported: bool
    supporting_evidence_index: int | None = None
    reason: str = Field(default="", max_length=10_000)


class VerifiedExplanation(BaseModel):
    """Final explanation or assistant answer after claim verification (FR-11, FR-12)."""

    model_config = STRICT_FROZEN_CONFIG

    answer_text: str = Field(min_length=1)
    mode: Literal["llm_verified", "deterministic_fallback", "scope_declined"]
    language: AssistantLanguage = "en"
    claims: list[ClaimCheckResult] = Field(default_factory=list)
    cited_evidence: list[Evidence] = Field(default_factory=list)
    generated_at: UtcDatetime
    notice_key: str = Field(default=EDUCATIONAL_NOTICE_KEY, min_length=1)
    contract_version: str = Field(default="1.0.0", min_length=1)


class ConversationContext(BaseModel):
    """Persisted conversation state returned with one answer (P09-011..017).

    The client sends `conversation_id` back on the next ask so switch,
    clear, compare, follow-up dates, corrections and topic changes act
    on the same owner-scoped thread. `action` names what this turn did;
    `company_id`/`peer_company_ids` are the carried context after the
    turn (null/empty after a clear). No claim text is carried over.
    """

    model_config = STRICT_FROZEN_CONFIG

    conversation_id: str = Field(min_length=1)
    action: str = Field(min_length=1, max_length=32)
    company_id: str | None = Field(default=None, min_length=1)
    company_label: str | None = Field(default=None, min_length=1, max_length=200)
    peer_company_ids: list[str] = Field(default_factory=list, max_length=20)
    period_year: int | None = Field(default=None, ge=1900, le=2100)
    topic: str | None = Field(default=None, max_length=64)
    language_kind: str = Field(default="en", max_length=16)
    expertise: str = Field(default="general", max_length=16)
    follow_ups: list[str] = Field(default_factory=list, max_length=6)
    plan_intent: str = Field(default="", max_length=64)
    tools_used: list[str] = Field(default_factory=list, max_length=13)


class AssistantAnswer(BaseModel):
    """One assistant ask response: the verified answer plus its record (FR-12, M8).

    `speak_text` is the verified answer text marked for speech, present
    only when speech was requested; it is always the same text as
    `answer.answer_text`. `audio_base64` carries spoken audio when the
    speech adapter produced any — the fake adapter produces none, so it
    stays null until a real provider is chosen.
    """

    model_config = STRICT_FROZEN_CONFIG

    answer: VerifiedExplanation
    history_id: str = Field(min_length=1)
    input_method: InputMethod
    speak_text: str | None = None
    audio_base64: str | None = None
    conversation: ConversationContext | None = None
    follow_ups: list[str] = Field(default_factory=list, max_length=6)
    contract_version: str = Field(default="1.0.0", min_length=1)


class AssistantHistoryEntry(BaseModel):
    """One saved assistant question + verified answer, owned by one user (FR-12, M8).

    The stored shape of one `assistant_history` row: the answer is the
    full `VerifiedExplanation`, so a history read returns exactly what
    was answered, with its citations and notice key. `company_id` is
    null for a standalone (no-company) educational ask; it is never a
    guessed or placeholder company.
    """

    model_config = STRICT_FROZEN_CONFIG

    id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    company_id: str | None = Field(default=None, min_length=1)
    conversation_id: str | None = Field(default=None, min_length=1)
    question: str = Field(min_length=1)
    input_method: InputMethod
    language: AssistantLanguage = "en"
    answer: VerifiedExplanation
    created_at: UtcDatetime
    contract_version: str = Field(default="1.0.0", min_length=1)
