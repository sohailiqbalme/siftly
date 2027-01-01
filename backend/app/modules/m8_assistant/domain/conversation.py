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

from app.modules.m8_assistant.domain import concepts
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
    # Canonical concepts the thread is about; an intent label alone
    # cannot identify the prior metric for a follow-up.
    focal_concepts: tuple[str, ...] = ()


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


def _focal_after_turn(
    state: ConversationState, plan: QueryPlan, action: str, question: str = ""
) -> tuple[str, ...]:
    """Focal concepts after one turn: explicit concepts win, follow-ups keep.

    A concept comparison naming one new concept keeps the carried one
    first ("how is it different from ROA" after ROE). Reference and
    language follow-ups keep the carried concepts untouched. Clearing
    the company or switching to product help drops stale concepts; a
    new named concept replaces the old topic. Switching company with
    no named concept and no explicit referent ("same question / what
    is it for this company") also drops the old company's referent,
    so a stale metric can never answer for the new company.
    """
    if action == "clear" or plan.answer_intent == "product_help":
        return ()
    named = tuple(c for c in plan.concept_ids if c != "cash")
    if action in ("switch", "correction", "compare") and not named:
        lowered = question.lower()
        referent = bool(re.search(r"\b(?:same|it|that|this|yehi|wohi)\b", lowered)) or any(
            word in question for word in ("یہی", "اسی", "وہی")
        )
        if not referent:
            return ()
    if plan.answer_intent in ("reference_followup", "language_followup"):
        return state.focal_concepts
    if plan.answer_intent == "concept_comparison" and len(named) == 1:
        carried = tuple(c for c in state.focal_concepts if c not in named)
        return (*carried[:1], *named) if carried else named
    if named:
        return named
    return state.focal_concepts


def apply_turn(state: ConversationState, question: str) -> TurnOutcome:
    """Apply one turn and update the focal concepts (see _apply_turn)."""
    outcome = _apply_turn(state, question)
    focal = _focal_after_turn(state, outcome.plan, outcome.action, question)
    language_kind = outcome.state.language_kind
    if outcome.plan.answer_intent == "language_followup":
        requested = concepts.requested_language(question)
        if requested is not None:
            language_kind = {"ur": "ur", "roman": "roman_ur", "en": "en"}[requested]
    if focal == outcome.state.focal_concepts and language_kind == outcome.state.language_kind:
        return outcome
    return TurnOutcome(
        replace(outcome.state, focal_concepts=focal, language_kind=language_kind),
        outcome.action,
        outcome.plan,
    )


def _apply_turn(state: ConversationState, question: str) -> TurnOutcome:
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
    # Word-boundary match: "profits from previous years" names a
    # retained-earnings mechanism, not a move to the previous period.
    if (
        any(
            re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", lowered)
            for word in _LAST_YEAR_WORDS
        )
        and state.period_year is not None
    ):
        followed = replace(state, period_year=state.period_year - 1, carried_claims=())
        return TurnOutcome(followed, "followup_date", plan)
    if (
        any(
            re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", lowered)
            for word in _NEXT_YEAR_WORDS
        )
        and state.period_year is not None
    ):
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
