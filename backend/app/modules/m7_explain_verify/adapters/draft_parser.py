"""Parse a provider's JSON reply into typed statements (FR-11).

Schema-invalid output is a provider failure (`LlmProviderError`), never
shown to the user: the caller fails over to the backup provider or to
the deterministic fallback. Parsing only checks the shape; the claim
verifier still checks every statement against the evidence afterwards.

The draft schema is strict and bounded: unknown fields are forbidden,
at most `MAX_STATEMENTS` statements, and each statement text is capped
at `MAX_TEXT_LENGTH` characters, so a runaway or prompt-injected reply
cannot smuggle unbounded text past the parser.
"""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.contracts.assistant import ExplanationStatement
from app.contracts.risk import FindingLabel
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    LlmDraft,
    LlmProviderError,
)

MAX_STATEMENTS = 8
MAX_TEXT_LENGTH = 1000
MAX_VALUE_LENGTH = 64
MAX_FINDING_ID_LENGTH = 128


class _DraftStatement(BaseModel):
    """One statement in a provider reply, bounded and extra-forbidding."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["plain", "number", "evaluative", "causal"]
    text: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH)
    value: str | None = Field(default=None, max_length=MAX_VALUE_LENGTH)
    evidence_index: int | None = Field(default=None, ge=0, le=10000)
    finding_id: str | None = Field(default=None, max_length=MAX_FINDING_ID_LENGTH)
    label: FindingLabel | None = None
    hypothesis: bool = False

    @field_validator("value", "finding_id", "label", mode="before")
    @classmethod
    def _empty_string_to_none(cls, value: object) -> object:
        """Treat empty string optional fields from JSON-mode models as null."""
        if value == "":
            return None
        return value


class _DraftPayload(BaseModel):
    """The JSON shape every provider is asked to return."""

    model_config = ConfigDict(extra="forbid")

    statements: list[_DraftStatement] = Field(min_length=1, max_length=MAX_STATEMENTS)


def _strip_code_fence(text: str) -> str:
    """Remove a markdown code fence if the model added one anyway."""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[-1].strip() == "```":
            lines = lines[1:-1]
        else:
            lines = lines[1:]
        return "\n".join(lines).strip()
    return stripped


def parse_draft_json(text: str, provider: str) -> LlmDraft:
    """Parse provider reply text into an `LlmDraft` or raise provider error."""
    if not text or not text.strip():
        raise LlmProviderError(provider, "empty_response")
    try:
        payload = json.loads(_strip_code_fence(text))
    except (json.JSONDecodeError, RecursionError) as exc:
        raise LlmProviderError(provider, "invalid_json") from exc
    try:
        parsed = _DraftPayload.model_validate(payload)
        statements = [
            ExplanationStatement(
                kind=statement.kind,
                text=statement.text,
                value=statement.value,
                evidence_index=statement.evidence_index,
                finding_id=statement.finding_id,
                label=statement.label,
                hypothesis=statement.hypothesis,
            )
            for statement in parsed.statements
        ]
    except ValidationError as exc:
        raise LlmProviderError(provider, "invalid_schema") from exc
    return LlmDraft(statements=statements)
