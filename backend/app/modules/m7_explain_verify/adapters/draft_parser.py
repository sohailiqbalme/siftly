"""Parse a provider's JSON reply into typed statements (FR-11).

Schema-invalid output is a provider failure (`LlmProviderError`), never
shown to the user: the caller fails over to the backup provider or to
the deterministic fallback. Parsing only checks the shape; the claim
verifier still checks every statement against the evidence afterwards.
"""

import json

from pydantic import BaseModel, Field, ValidationError

from app.contracts.assistant import ExplanationStatement
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    LlmDraft,
    LlmProviderError,
)


class _DraftPayload(BaseModel):
    """The JSON shape every provider is asked to return."""

    statements: list[ExplanationStatement] = Field(min_length=1)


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
    except json.JSONDecodeError as exc:
        raise LlmProviderError(provider, "invalid_json") from exc
    try:
        parsed = _DraftPayload.model_validate(payload)
    except ValidationError as exc:
        raise LlmProviderError(provider, "invalid_schema") from exc
    return LlmDraft(statements=list(parsed.statements))
