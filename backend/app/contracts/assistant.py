"""Explanation, claim verifier, and assistant contracts (FR-11, FR-12, FR-13, M7/M8)."""

from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.evidence import Evidence
from app.contracts.value_types import STRICT_FROZEN_CONFIG, UtcDatetime


class ClaimCheckResult(BaseModel):
    """Verification outcome for one numerical or evaluative claim (FR-11, M7)."""

    model_config = STRICT_FROZEN_CONFIG

    claim_text: str = Field(min_length=1)
    supported: bool
    supporting_evidence_index: int | None = None
    reason: str = ""


class VerifiedExplanation(BaseModel):
    """Final explanation or assistant answer after claim verification (FR-11, FR-12)."""

    model_config = STRICT_FROZEN_CONFIG

    answer_text: str = Field(min_length=1)
    mode: Literal["llm_verified", "deterministic_fallback", "scope_declined"]
    language: Literal["en", "ur"] = "en"
    claims: list[ClaimCheckResult] = Field(default_factory=list)
    cited_evidence: list[Evidence] = Field(default_factory=list)
    generated_at: UtcDatetime
    contract_version: str = Field(default="1.0.0", min_length=1)
