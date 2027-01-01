"""Deterministic query planner for the assistant (Phase 08/09).

One job: turn a question into an explicit plan — understanding,
retrieval, computation and composition kept separate (P08-001) — so
routing is inspectable and testable instead of a fixed intent
template. The planner only *plans*: it names the allowlisted tools
and knowledge collections an answer may use, the entities and period
the question itself names (before any selected context, P09-010),
the expertise level, and whether clarification is materially needed.
Execution goes through `tools.ToolExecutor`; composition and
verification stay in M7. No model decides routing and no plan can
request advice, prediction, SQL or a network call.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.modules.m8_assistant.domain.classifier import classify_question
from app.modules.m8_assistant.domain.entity_aliases import Entity, resolve_entities
from app.modules.m8_assistant.domain.standalone import detect_script

Expertise = Literal["student", "general", "analyst"]
LanguageKind = Literal["en", "ur", "roman_ur", "mixed"]

_STUDENT_WORDS = ("student", "beginner", "simple words", "explain simply", "school", "college")
_ANALYST_WORDS = ("analyst", "denominator", "reconciliation", "attribution", "in detail")
_URDU_SCRIPT = re.compile(r"[\u0600-\u06FF]")
_LATIN_WORD = re.compile(r"[A-Za-z]{3,}")


@dataclass(frozen=True)
class QueryPlan:
    """One inspectable plan: understanding separate from execution."""

    question: str
    language_kind: LanguageKind
    intent: str
    entities: tuple[Entity, ...]
    ambiguous: tuple[str, ...]
    metric_ids: tuple[str, ...]
    rule_ids: tuple[str, ...]
    line_item_keys: tuple[str, ...]
    period_year: int | None
    expertise: Expertise
    tools: tuple[str, ...]
    collections: tuple[str, ...]
    needs_company: bool
    needs_clarification: bool
    compare: bool
    # Explicit answer intent + canonical concepts + scope + evidence
    # requirements, so routing is inspectable before execution.
    answer_intent: str = "unmatched"
    concept_ids: tuple[str, ...] = ()
    entity_scope: str = "none"  # none|selected|named|peers|ambiguous
    evidence_requirements: tuple[str, ...] = ()


def detect_language_kind(question: str) -> LanguageKind:
    """English, Urdu script, Roman Urdu, or mixed (P09-020..023).

    Mixed means Urdu script together with Latin words (a metric name
    in English inside an Urdu question is the common case), or Roman
    Urdu markers together with a long English clause.
    """
    script = detect_script(question)
    has_urdu = bool(_URDU_SCRIPT.search(question))
    latin_words = _LATIN_WORD.findall(question)
    if has_urdu and latin_words:
        return "mixed"
    if script == "ur":
        return "ur"
    if script == "roman":
        return "roman_ur"
    return "en"


def detect_expertise(question: str) -> Expertise:
    """Student, analyst, or general wording (same facts, P09-041/042)."""
    lowered = question.lower()
    if any(word in lowered for word in _STUDENT_WORDS):
        return "student"
    if any(word in lowered for word in _ANALYST_WORDS):
        return "analyst"
    return "general"


def plan_query(question: str, *, selected_company_id: str | None = None) -> QueryPlan:
    """Build the plan for one question.

    Entities named in the question win over selected context: when
    the question names a company, the plan carries that company even
    if another is selected; the caller decides switch versus
    clarification. A company-specific intent with no named or
    selected company needs a company first.
    """
    clean = question.strip()
    classification = classify_question(clean)
    resolution = resolve_entities(clean)
    lowered = clean.lower()
    compare = len(resolution.entities) >= 2 or classification.intent == "comparison"
    tools: list[str] = []
    collections: list[str] = []
    intent = classification.intent
    if classification.answer_kind in (
        "definition",
        "concept_comparison",
        "concept_explanation",
        "reference_followup",
        "language_followup",
    ):
        tools.append("education")
        collections.extend(["education", "accounting_definitions", "bilingual_terminology"])
    elif classification.answer_kind == "clarification":
        # Fail closed with a clarification: no tool may substitute an
        # ingredient figure or retrieved text for the unclear figure.
        pass
    elif classification.answer_kind == "product_help":
        tools.append("product_help")
        collections.append("product_workflows")
    elif intent == "definition":
        tools.append("education")
        if classification.metric_ids:
            tools.append("metrics")
        collections.extend(["education", "accounting_definitions", "bilingual_terminology"])
    elif intent == "metric":
        tools.append("metrics")
    elif intent == "line_item":
        tools.append("statements")
    elif intent == "finding":
        tools.append("risk")
        collections.append("education")
    elif intent == "comparison":
        tools.extend(["metrics", "peers"])
        collections.append("peer_methodology")
    elif intent == "summary":
        tools.extend(["metrics", "risk", "filings"])
    else:
        tools.extend(["education", "product_help"])
        collections.extend(["education", "product_workflows", "academic_methods"])
    if any(word in lowered for word in ("screen", "screener", "filter companies")):
        tools.append("screens")
        collections.append("product_workflows")
    if any(word in lowered for word in ("inflation", "mehngai", "مہنگائی", "economy", "macro")):
        tools.append("macro_data")
        collections.append("economic_indicators")
    if any(word in lowered for word in ("news", "headline", "event")):
        tools.append("news")
    if any(word in lowered for word in ("last year", "previous year", "history of", "changed")):
        tools.append("historical_changes")
    # Deduplicate, preserving order.
    tools = list(dict.fromkeys(tools))
    collections = list(dict.fromkeys(collections))
    company_specific = intent in ("metric", "line_item", "finding", "comparison", "summary")
    # Educational kinds never need a selected company, even when the
    # legacy intent looks company-specific (concept comparison).
    educational = classification.answer_kind in (
        "definition",
        "concept_comparison",
        "concept_explanation",
        "product_help",
        "reference_followup",
        "language_followup",
    )
    needs_company = (
        company_specific
        and not educational
        and not resolution.entities
        and selected_company_id is None
    )
    if resolution.ambiguous:
        entity_scope = "ambiguous"
    elif len(resolution.entities) >= 2 or classification.answer_kind == "peer_comparison":
        entity_scope = "peers"
    elif resolution.entities:
        entity_scope = "named"
    elif selected_company_id is not None and not educational:
        entity_scope = "selected"
    else:
        entity_scope = "none"
    evidence_requirements = {
        "definition": ("methodology_reference",),
        "concept_comparison": ("methodology_reference",),
        "concept_explanation": ("methodology_reference",),
        "product_help": ("product_workflow",),
        "value": ("issuer_observation", "period", "unit", "source"),
        "peer_comparison": ("issuer_observation", "peer_median_range", "cohort"),
        "source_of_value": ("issuer_observation", "filing_locator"),
        "reference_followup": ("methodology_reference",),
        "language_followup": ("carried_concepts",),
    }.get(classification.answer_kind, ())
    return QueryPlan(
        question=clean,
        language_kind=detect_language_kind(clean),
        intent=intent,
        entities=resolution.entities,
        ambiguous=resolution.ambiguous,
        metric_ids=classification.metric_ids,
        rule_ids=classification.rule_ids,
        line_item_keys=classification.line_item_keys,
        period_year=classification.period_year,
        expertise=detect_expertise(clean),
        tools=tuple(tools),
        collections=tuple(collections),
        needs_company=needs_company,
        needs_clarification=resolution.needs_clarification,
        compare=compare,
        answer_intent=classification.answer_kind,
        concept_ids=classification.concept_ids,
        entity_scope=entity_scope,
        evidence_requirements=evidence_requirements,
    )
