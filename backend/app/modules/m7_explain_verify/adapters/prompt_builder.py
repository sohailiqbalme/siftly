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
                "period_type": (context.period_type if context else "") or _NOT_AVAILABLE,
                "issuer": (context.issuer if context else "") or _NOT_AVAILABLE,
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
    required_notes = ""
    if prompt.required_notes:
        notes = "\n".join(f"- {note}" for note in prompt.required_notes)
        required_notes = (
            "Required deterministic corrections/notes — include each of "
            "these statements EXACTLY as written, before your explanation; "
            "never omit, soften or contradict them:\n" + notes + "\n"
        )
    return (
        "You are a friendly financial assistant explaining verified company "
        "figures to a beginner with no finance background. Write in simple, "
        "clear everyday words so anyone can understand easily.\n"
        f"Subject: {prompt.subject}\n"
        f"Answer language: {language}. Write every statement text in "
        f"{language}.\n"
        "Style and structure:\n"
        "- Start with 1 direct plain sentence answering the question simply.\n"
        "- Follow with 1 short plain sentence explaining what the figure "
        "means in everyday terms (for example, how much of sales is kept as "
        "profit, or whether the company has enough cash for short-term bills), "
        "WITHOUT inventing extra example numbers.\n"
        "- Keep the reply short and clean (at most 5-6 concise statements, "
        f"never above {MAX_STATEMENTS}).\n"
        "- Avoid raw filing/system codes (never write SEC_EDGAR, accession "
        "numbers like 0001018724-26-000040, MET-xxx, or RULE-xxx in text; "
        'say "official company filings" instead).\n'
        "Strict verification rules:\n"
        "- Explain ONLY the figures and findings in the verified fact pack "
        "below. Use no outside knowledge and no other numbers.\n"
        "- Reply with JSON only, no markdown, in this shape: "
        '{"statements": [{"kind": "plain|number|evaluative|causal", '
        '"text": "..."}]} (omit unused optional fields or set them to null; '
        'never use empty strings "").\n'
        "- A number statement states ONE figure in a simple, readable "
        'sentence (never output a bare number alone): set kind="number", '
        "copy the evidence result string EXACTLY, character for character, "
        'into the value field (value is the raw decimal "result" like '
        '"0.120000", NEVER "12.0%"), include that item\'s display_value '
        "EXACTLY inside the sentence, use the full ISO period date (e.g. "
        "2026-09-30 — NEVER write a standalone 4-digit year like 2026), "
        "and set evidence_index to that item's integer index. Include NO "
        "other number or illustrative example (never write $100, 10%, etc.).\n"
        "- If you mention a reporting period, copy that evidence item's "
        "period exactly; never state a different year, quarter or date "
        "for a figure.\n"
        '- An evaluative statement repeats one finding simply: set kind="evaluative", '
        "set finding_id and label exactly as given in the fact pack, and "
        "include no unlinked numbers.\n"
        "- Do NOT use causal words (because, due to, caused by, led to, "
        "driven by, as a result of, owing to, thanks to) inside plain or "
        'number statements; either phrase neutrally (e.g. "while", "alongside") '
        'or use kind="causal" with "hypothesis": true.\n'
        "- No buy, sell, or hold advice. No price prediction. No "
        "personalised advice. Never write forecast, undervalued, overvalued, "
        "good investment, worth buying, or you should. Do not ask for or "
        "mention personal data.\n"
        "- If the question is personal or unrelated to this stock analysis "
        "platform or the selected company's figures, respond with ONE plain "
        "statement politely saying you only answer questions about this "
        "platform and the selected company's verified stock analysis.\n"
        "- If the specific figure asked about is missing or not available in "
        "the fact pack, say so plainly in simple words and briefly summarize "
        "what verified figures are available.\n"
        f"{required_notes}"
        f"Verified fact pack: {fact_pack}\n"
        f"User question: {question if question else '(none — explain the figures simply)'}"
    )
