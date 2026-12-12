"""M7 explanation and claim verification HTTP request and response Pydantic schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.contracts.risk import RiskFinding


class ExplainRequest(BaseModel):
    """Optional user question and explicit answer language (FR-11, FR-13).

    `language` is the caller's explicit selection; the answer language
    is never inferred from the question's script alone when it is set.
    """

    model_config = ConfigDict(extra="forbid")

    question: str | None = Field(default=None, min_length=1, max_length=1000)
    language: Literal["en", "ur"] | None = None


class VerifyRequest(BaseModel):
    """A caller-supplied draft plus its evidence and findings to verify (FR-11)."""

    model_config = ConfigDict(extra="forbid")

    statements: list[ExplanationStatement] = Field(min_length=1, max_length=256)
    evidence: list[Evidence] = Field(default_factory=list, max_length=256)
    findings: list[RiskFinding] = Field(default_factory=list, max_length=256)
