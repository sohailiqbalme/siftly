"""Shared prompt text for every real LLM provider (FR-11).

One builder for Gemini, Groq, and any future provider, so swapping a
provider never changes what the model is told. The prompt carries only
verified evidence, verified findings, and the user's question — no
personal data, no database rows, no external facts. The model must
answer with JSON statements only; the claim verifier then checks every
statement before anything is shown.
"""

import json
import re
from typing import Any

from app.modules.m7_explain_verify.adapters.llm_adapter import LlmPrompt

# Urdu is written in the Arabic script block; a question using it gets an
# Urdu answer, anything else gets English (the two supported languages).
_URDU_SCRIPT = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")

# JSON Schema for the draft, shared by providers that accept one
# (Gemini responseSchema). Groq is asked for a JSON object and the same
# shape is enforced by pydantic parsing either way.
STATEMENTS_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "statements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": {
                        "type": "string",
                        "enum": ["plain", "number", "evaluative", "causal"],
                    },
                    "text": {"type": "string"},
                    "value": {"type": "string", "nullable": True},
                    "evidence_index": {"type": "integer", "nullable": True},
                    "finding_id": {"type": "string", "nullable": True},
                    "label": {
                        "type": "string",
                        "enum": ["risk_finding", "neutral_observation"],
                        "nullable": True,
                    },
                    "hypothesis": {"type": "boolean"},
                },
                "required": ["kind", "text"],
            },
        }
    },
    "required": ["statements"],
}


def question_language(question: str | None) -> str:
    """Return "Urdu" when the question uses Urdu script, else "English"."""
    if question and _URDU_SCRIPT.search(question):
        return "Urdu"
    return "English"


def build_prompt_text(prompt: LlmPrompt) -> str:
    """Build the provider-neutral instruction + verified fact pack."""
    language = question_language(prompt.question)
    evidence_lines = [
        {
            "evidence_index": index,
            "source": record.source,
            "filing_or_field": record.filing_or_field,
            "formula": record.formula,
            "result": record.result,
        }
        for index, record in enumerate(prompt.evidence)
    ]
    finding_lines = [
        {
            "finding_id": finding.finding_id,
            "rule_id": finding.rule_id,
            "name": finding.name,
            "label": finding.label,
            "period_end": finding.period_end.isoformat(),
            "reason": finding.reason,
        }
        for finding in prompt.findings
    ]
    fact_pack = json.dumps(
        {"evidence": evidence_lines, "findings": finding_lines},
        ensure_ascii=False,
    )
    question = prompt.question.strip() if prompt.question else ""
    return (
        "You explain already-calculated, verified company figures in plain "
        "words for education. You never calculate, extract, or invent "
        "numbers.\n"
        f"Subject: {prompt.subject}\n"
        f"Answer language: {language}. Write every statement text in "
        f"{language}.\n"
        "Rules:\n"
        "- Explain ONLY the figures and findings in the verified fact pack "
        "below. Use no outside knowledge and no other numbers.\n"
        "- Reply with JSON only, no markdown, in exactly this shape: "
        '{"statements": [{"kind": "plain|number|evaluative|causal", '
        '"text": "...", "value": "...", "evidence_index": 0, '
        '"finding_id": "...", "label": "...", "hypothesis": false}]}\n'
        "- A number statement states one figure: copy the evidence result "
        "string EXACTLY, character for character, into both the text and "
        "the value field (value is a string), and set evidence_index to "
        "that evidence item. Never round, reformat, convert, or compute a "
        "new number.\n"
        "- An evaluative statement repeats one finding: set finding_id and "
        "label exactly as given in the fact pack.\n"
        "- A causal statement is allowed only as a clearly marked "
        'hypothesis: set "hypothesis": true. Prefer plain statements.\n'
        "- Plain statements carry no numbers and no claims beyond the fact "
        "pack. Keep the whole answer short: at most 8 statements.\n"
        "- No buy, sell, or hold advice. No price prediction. No "
        "personalised advice. Do not ask for or mention personal data.\n"
        "- If the question cannot be answered from the fact pack, say so in "
        "one plain statement and still explain the figures given.\n"
        f"Verified fact pack: {fact_pack}\n"
        f"User question: {question if question else '(none — explain the figures)'}"
    )
