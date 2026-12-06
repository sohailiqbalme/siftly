"""DRAFT: Explanation, claim verifier, and assistant contracts (FR-11, FR-12, FR-13, M7/M8)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.contracts.evidence import Evidence


class ClaimCheckResult(BaseModel):
    """Verification outcome for one numerical or evaluative claim (FR-11, M7)."""

    claim_text: str
    supported: bool
    supporting_evidence_index: int | None = None
    reason: str = ""


class VerifiedExplanation(BaseModel):
    """Final explanation or assistant answer after claim verification (FR-11, FR-12)."""

    answer_text: str
    mode: Literal["llm_verified", "deterministic_fallback", "scope_declined"]
    language: Literal["en", "ur"] = "en"
    claims: list[ClaimCheckResult] = Field(default_factory=list)
    cited_evidence: list[Evidence] = Field(default_factory=list)
    generated_at: datetime
