"""Assistant conversation state: switch, clear, compare, follow-ups.

One job: the per-thread context an answer may carry over — selected
company, comparison peers, period, topic, language, expertise — and
how one user turn changes it (P09-011..017). State is keyed by
(owner, thread): a different user or a different thread never sees
another conversation's company, period or claims. A correction
("no, I meant Microsoft", "for 2023 instead") replaces the corrected
field and drops carried claims about the old value; a topic change
keeps the company but drops the old topic's claims; clearing the
company drops company claims too. Nothing here answers a question or
states a figure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from app.modules.m8_assistant.domain.entity_aliases import resolve_entities
from app.modules.m8_assistant.domain.planner import QueryPlan, plan_query

_CLEAR_WORDS = (
    "clear company",
    "remove company",
    "no company",
    "deselect",
    "company hatao",
    "company clear",
    "کمپنی صاف کریں",
    "کمپنی ہٹاؤ",
)
_CORRECTION_WORDS = ("no,", "no ", "i meant", "actually", "instead", "correction", "galat")
_LAST_YEAR_WORDS = ("last year", "previous year", "year before", "pichla saal", "پچھلا سال")
_NEXT_YEAR_WORDS = ("next year", "following year", "agla saal")
_YEAR = re.compile(r"\b(19\d{2}|20\d{2})\b")


@dataclass(frozen=True)
class ConversationState:
    """Carried context for one (owner, thread) conversation."""

    owner_id: str
    thread_id: str
    company_ticker: str | None = None
    peer_tickers: tuple[str, ...] = ()
    period_year: int | None = None
    topic: str | None = None
    language_kind: str = "en"
    expertise: str = "general"
    carried_claims: tuple[str, ...] = ()


@dataclass(frozen=True)
class TurnOutcome:
    """New state plus what the turn did, for honest UI wording."""

    state: ConversationState
    action: str  # switch|clear|compare|followup_date|correction|topic_change|ask|clarify
    plan: QueryPlan


class ConversationStore:
    """In-memory (owner, thread) store with strict isolation.

    Persistence stays in assistant history (owner-scoped rows); this
    store holds only the live carried context. Reading another
    owner's thread returns a fresh empty state for the caller, never
    the other owner's context.
    """

    def __init__(self) -> None:
        self._states: dict[tuple[str, str], ConversationState] = {}

    def get(self, owner_id: str, thread_id: str) -> ConversationState:
        """The caller's own state for a thread, or a fresh one."""
        return self._states.get((owner_id, thread_id)) or ConversationState(owner_id, thread_id)

    def put(self, state: ConversationState) -> ConversationState:
        """Store state under its own (owner, thread) key only."""
        self._states[(state.owner_id, state.thread_id)] = state
        return state

    def delete(self, owner_id: str, thread_id: str) -> bool:
        """Delete the caller's own thread context; others are untouched."""
        return self._states.pop((owner_id, thread_id), None) is not None


def apply_turn(state: ConversationState, question: str) -> TurnOutcome:
    """Apply one user turn to carried context and return the new state.

    Order: clear, then a named-company switch/compare, then a date
    follow-up, then a correction, then a topic change, else a plain
    ask in the current context. Entities named in the question win
    over the carried company (P09-010); material ambiguity asks for
    clarification and changes nothing.
    """
    clean = question.strip()
    lowered = clean.lower()
    plan = plan_query(clean, selected_company_id=state.company_ticker)
    if any(word in lowered for word in _CLEAR_WORDS):
        cleared = replace(
            state, company_ticker=None, peer_tickers=(), carried_claims=(), topic=None
        )
        return TurnOutcome(cleared, "clear", plan)
    if plan.needs_clarification:
        return TurnOutcome(state, "clarify", plan)
    correction = any(word in lowered for word in _CORRECTION_WORDS)
    if len(plan.entities) >= 2:
        compared = replace(
            state,
            company_ticker=plan.entities[0].ticker,
            peer_tickers=tuple(entity.ticker for entity in plan.entities[1:]),
            topic=plan.intent,
            language_kind=plan.language_kind,
            expertise=plan.expertise,
            carried_claims=(),
        )
        return TurnOutcome(compared, "compare", plan)
    if len(plan.entities) == 1 and plan.entities[0].ticker != state.company_ticker:
        switched = replace(
            state,
            company_ticker=plan.entities[0].ticker,
            peer_tickers=(),
            topic=plan.intent,
            language_kind=plan.language_kind,
            expertise=plan.expertise,
            carried_claims=(),
        )
        return TurnOutcome(switched, "correction" if correction else "switch", plan)
    year_match = _YEAR.search(clean)
    if any(word in lowered for word in _LAST_YEAR_WORDS) and state.period_year is not None:
        followed = replace(state, period_year=state.period_year - 1, carried_claims=())
        return TurnOutcome(followed, "followup_date", plan)
    if any(word in lowered for word in _NEXT_YEAR_WORDS) and state.period_year is not None:
        followed = replace(state, period_year=state.period_year + 1, carried_claims=())
        return TurnOutcome(followed, "followup_date", plan)
    if correction and year_match is not None:
        corrected = replace(state, period_year=int(year_match.group(1)), carried_claims=())
        return TurnOutcome(corrected, "correction", plan)
    if state.topic is not None and plan.intent != state.topic and plan.intent != "unmatched":
        changed = replace(
            state,
            topic=plan.intent,
            period_year=plan.period_year or state.period_year,
            language_kind=plan.language_kind,
            expertise=plan.expertise,
            carried_claims=(),
        )
        return TurnOutcome(changed, "topic_change", plan)
    asked = replace(
        state,
        topic=plan.intent if plan.intent != "unmatched" else state.topic,
        period_year=plan.period_year or state.period_year,
        language_kind=plan.language_kind,
        expertise=plan.expertise,
    )
    return TurnOutcome(asked, "ask", plan)


def follow_up_suggestions(state: ConversationState, language: str = "en") -> tuple[str, ...]:
    """Relevant next questions for the current context (P09-019).

    Suggestions name no figure and promise no unavailable feature:
    with a company they ask about its verified figures and sources;
    without one they ask what figures mean.
    """
    if language == "ur":
        if state.company_ticker:
            return (
                "اس کمپنی کے منافع کے بارے میں بتائیں",
                "قرض کی صورتحال کیا ہے؟",
                "اس کا ماخذ فائلنگ دکھائیں",
            )
        return ("خالص منافع کا تناسب کیا ہے؟", "ہم عصر موازنہ کیسے کام کرتا ہے؟")
    if state.company_ticker:
        return (
            "What does the latest filing show for profit?",
            "How does the debt compare with peers?",
            "Show the source filing for that figure",
        )
    return (
        "What is net margin?",
        "How does peer comparison work?",
        "What do the risk checks look at?",
    )


def resolve_named_company(question: str) -> tuple[str, ...]:
    """Tickers clearly named in a question, in order (empty if none)."""
    return tuple(entity.ticker for entity in resolve_entities(question).entities)
