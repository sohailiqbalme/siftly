"""M7 explanation and claim verification HTTP request and response Pydantic schemas."""

from pydantic import BaseModel, Field

from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.contracts.risk import RiskFinding


class ExplainRequest(BaseModel):
    """Optional user question for an explanation (FR-11, FR-13)."""

    question: str | None = Field(default=None, min_length=1, max_length=1000)


class VerifyRequest(BaseModel):
    """A caller-supplied draft plus its evidence and findings to verify (FR-11)."""

    statements: list[ExplanationStatement] = Field(min_length=1, max_length=256)
    evidence: list[Evidence] = Field(default_factory=list)
    findings: list[RiskFinding] = Field(default_factory=list)
