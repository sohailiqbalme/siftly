"""Shared prompt text for every real LLM provider (FR-11).

One builder for Gemini, Groq, and any future provider, so swapping a
provider never changes what the model is told. The prompt carries only
verified evidence, verified findings, and the user's question — no
personal data, no database rows, no external facts. The model must
answer with JSON statements only; the claim verifier then checks every
statement (including its displayed text) before anything is shown.

Each evidence line in the fact pack carries the metric name, period,
unit, currency, source and as-of date alongside the result, so the
model never has to guess what a figure is. ``as_of`` is the
filing/period date supplied by the caller (falling back to the period
end); the Evidence calculation timestamp is labelled honestly as
``calculated_at``, never presented as the as-of date. A field the
caller did not supply is rendered "not available", never invented.
Finding reasons
are stripped of numbers that are not linked to the finding's evidence,
so the model cannot repeat an unverified figure from a reason string.
"""

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from app.contracts.risk import RiskFinding
from app.core.plain_format import format_metric_value
from app.modules.m7_explain_verify.adapters.draft_parser import MAX_STATEMENTS
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmPrompt
from app.modules.m7_explain_verify.domain.number_match import (
    values_match_at_stored_precision,
)
from app.modules.m7_explain_verify.domain.text_guard import numeric_tokens

# Urdu is written in the Arabic script block. Script is only a fallback
# signal: an explicit answer language on the prompt always wins, so a
# Roman-Urdu question with Urdu selected still gets an Urdu answer.
_URDU_SCRIPT = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")

_NOT_AVAILABLE = "not available"

# JSON Schema for the draft, shared by providers that accept one
# (Gemini responseSchema). Groq is asked for a JSON object and the same
# shape is enforced by pydantic parsing either way.
STATEMENTS_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "statements": {
            "type": "array",
            "maxItems": MAX_STATEMENTS,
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


def question_language(question: str | None, requested: str | None = None) -> str:
    """Return the answer language name: explicit choice first, script second.

    `requested` is the caller's explicit selection ("en"/"ur"); only
    when it is absent does the question's script decide (Urdu script
    gets Urdu, anything else English).
    """
    if requested == "ur":
        return "Urdu"
    if requested == "en":
        return "English"
    if question and _URDU_SCRIPT.search(question):
        return "Urdu"
    return "English"


def _sanitized_reason(finding: RiskFinding) -> str:
    """The finding reason with unlinked numbers removed.

    A number linked to the finding's evidence (its result or an input
    value) stays; any other numeric token is replaced so the model
    cannot repeat a figure the evidence does not support. The finding
    itself is unchanged — this only shapes what the model sees.
    """
    linked: set[str] = set()
    linked.update(numeric_tokens(finding.evidence.result))
    for value in finding.evidence.inputs.values():
        linked.update(numeric_tokens(value))
    reason = finding.reason
    for token in sorted(set(numeric_tokens(reason)), key=len, reverse=True):
        if token in linked:
            continue
        if any(values_match_at_stored_precision(token, known) for known in linked):
            continue
        reason = reason.replace(token, "[see evidence]")
    return reason


def _display_value(result: str, metric_id: str, unit: str, currency: str, language: str) -> str:
    """The plain display form of an evidence result, computed here.

    The model copies this string into its text; it never formats or
    converts a number itself. The metric id decides the metric-specific
    forms — growth keeps its sign (``+17.8%``) and the Piotroski score
    reads against its scale top (``8 of 9``) — exactly as in the
    deterministic company summary. A currency unit displays in the
    statement currency when known. A non-decimal result displays as
    itself.
    """
    try:
        value = Decimal(result)
    except InvalidOperation:
        return result
    lang = "ur" if language == "Urdu" else "en"
    effective_unit = currency or unit if len(unit) == 3 and unit.isalpha() else unit
    return format_metric_value(metric_id, effective_unit, value, lang)


def build_prompt_text(prompt: LlmPrompt) -> str:
    """Build the provider-neutral instruction + verified fact pack."""
    language = question_language(prompt.question, prompt.language)
    evidence_lines = []
    for index, record in enumerate(prompt.evidence):
        context = prompt.evidence_context[index] if index < len(prompt.evidence_context) else None
        evidence_lines.append(
            {
                "evidence_index": index,
                "metric_name": (context.metric_name if context else "") or _NOT_AVAILABLE,
                "period": (context.period if context else "") or _NOT_AVAILABLE,
                "unit": (context.unit if context else "") or _NOT_AVAILABLE,
                "currency": (context.currency if context else "") or _NOT_AVAILABLE,
                "source": record.source,
                "filing_or_field": record.filing_or_field,
                "formula": record.formula,
                "result": record.result,
                "display_value": _display_value(
                    record.result,
                    context.metric_id if context else "",
                    context.unit if context else "",
                    context.currency if context else "",
                    language,
                ),
                # Filing/period date the figure is as of; the Evidence
                # timestamp is when it was calculated, labelled as such.
                "as_of": (context.as_of if context else "")
                or (context.period if context else "")
                or _NOT_AVAILABLE,
                "calculated_at": record.timestamp.date().isoformat(),
            }
        )
    finding_lines = [
        {
            "finding_id": finding.finding_id,
            "rule_id": finding.rule_id,
            "name": finding.name,
            "label": finding.label,
            "period_end": finding.period_end.isoformat(),
            "reason": _sanitized_reason(finding),
            "evidence_result": finding.evidence.result,
            "evidence_source": finding.evidence.source,
            "as_of": finding.period_end.isoformat(),
            "calculated_at": finding.evidence.timestamp.date().isoformat(),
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
        "- A number statement states one figure in a short plain "
        'sentence: you MUST set kind="number", copy the evidence result '
        "string EXACTLY, character for character, into the value field "
        "(value is a string), copy that item's display_value EXACTLY "
        "into the text, and set evidence_index to that evidence item's "
        "integer index. The text must contain that display_value and no "
        "other number. Never omit evidence_index or value, and never "
        "round, reformat, convert, or compute a new number yourself.\n"
        "- An evaluative statement repeats one finding: you MUST set "
        'kind="evaluative", set finding_id and label exactly as given in '
        "the fact pack. Its text must contain no number that is not in "
        "that finding's evidence.\n"
        "- A causal statement is allowed only as a clearly marked "
        'hypothesis: set "hypothesis": true. Prefer plain statements.\n'
        "- Plain statements carry no numbers and no claims beyond the fact "
        f"pack. Keep the whole answer short: at most {MAX_STATEMENTS} "
        "statements.\n"
        "- If you mention a reporting period, copy that evidence item's "
        "period exactly; never state a different year, quarter or date "
        "for a figure.\n"
        "- No buy, sell, or hold advice. No price prediction. No "
        "personalised advice. Do not ask for or mention personal data.\n"
        "- If the question cannot be answered from the fact pack, say so in "
        "one plain statement and still explain the figures given.\n"
        f"Verified fact pack: {fact_pack}\n"
        f"User question: {question if question else '(none — explain the figures)'}"
    )
