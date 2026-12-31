"""Sentence-level evidence binding and claim checks (P08-010..017).

One job: check that every factual sentence is bound to one evidence
fact and that the sentence agrees with that fact on entity, period,
direction/sign, unit/currency/magnitude, denominator/formula and
attribution. Invented links and citation markers pointing nowhere
block. This sits beside `verifier.py` (which checks structured
statements against Evidence records); this module checks the
sentence-level bindings a composed answer carries, so the right
figure under the wrong company, year, sign, unit or denominator is
blocked exactly like a wrong figure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from app.modules.m7_explain_verify.domain.profit_reconciliation import (
    AttributionKind,
    classify_attribution,
)
from app.modules.m7_explain_verify.domain.text_guard import (
    advice_or_prediction_in,
    causal_claim_in,
)

_UP_WORDS = ("rose", "rise", "increased", "increase", "grew", "growth", "higher", "up")
_DOWN_WORDS = ("fell", "fall", "decreased", "decrease", "declined", "decline", "lower", "down")
_CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "Rs": "PKR", "₨": "PKR"}
_SCALES = {"thousand": Decimal(10) ** 3, "million": Decimal(10) ** 6, "billion": Decimal(10) ** 9}
_LINK = re.compile(r"https?://[^\s)]+|\[[^\]]*\]\(([^)]+)\)")
_CITATION = re.compile(r"\[(\d+)\]")
_NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


@dataclass(frozen=True)
class EvidenceFact:
    """One verified fact a sentence may bind to."""

    entity: str
    period: str  # e.g. "2024" or "2024-09-30"
    value: Decimal | None = None
    unit: str = ""  # percent | ratio | currency | count | multiple
    currency: str = ""
    denominator: str = ""  # e.g. "revenue", "shareholders' equity"
    formula: str = ""
    source: str = ""
    allowed_links: tuple[str, ...] = ()


@dataclass(frozen=True)
class BoundSentence:
    """One composed sentence and the fact it claims to state."""

    text: str
    evidence_index: int | None = None
    attribution: AttributionKind | None = None
    # Plain/evaluative/causal LLM statements are bound through the
    # structured verifier (finding link / linked numbers), not an
    # evidence index; they still get link/advice/causality checks here.
    requires_binding: bool = True


@dataclass(frozen=True)
class SentenceCheck:
    """Verification outcome for one bound sentence."""

    text: str
    supported: bool
    evidence_index: int | None = None
    failures: tuple[str, ...] = field(default_factory=tuple)


def _is_factual(text: str) -> bool:
    lowered = text.lower()
    if _NUMBER.search(text):
        return True
    return any(
        re.search(rf"\b{word}\b", lowered) for word in (*_UP_WORDS, *_DOWN_WORDS, "profit", "debt")
    )


def _direction(text: str) -> int:
    lowered = text.lower()
    up = any(re.search(rf"\b{word}\b", lowered) for word in _UP_WORDS)
    down = any(re.search(rf"\b{word}\b", lowered) for word in _DOWN_WORDS)
    if up and not down:
        return 1
    if down and not up:
        return -1
    return 0


def _check_sentence(
    sentence: BoundSentence, facts: list[EvidenceFact], known_entities: tuple[str, ...]
) -> SentenceCheck:
    text = sentence.text
    lowered = text.lower()
    failures: list[str] = []
    if advice_or_prediction_in(text):
        failures.append("advice or prediction in sentence")
    # Invented links / dangling citations block even on plain text.
    for match in _LINK.finditer(text):
        link = match.group(1) or match.group(0)
        allowed = {allowed_link for fact in facts for allowed_link in fact.allowed_links} | {
            fact.source for fact in facts if fact.source.startswith("http")
        }
        if link not in allowed:
            failures.append(f"invented link: {link}")
    for match in _CITATION.finditer(text):
        if int(match.group(1)) < 1 or int(match.group(1)) > len(facts):
            failures.append(f"citation [{match.group(1)}] has no evidence")
    if not _is_factual(text):
        return SentenceCheck(text, not failures, sentence.evidence_index, tuple(failures))
    index = sentence.evidence_index
    if index is None and not sentence.requires_binding:
        if causal_claim_in(text) and classify_attribution(text) == "unsupported_causality":
            failures.append("unsupported causality: causal claim with no sourced attribution")
        return SentenceCheck(text, not failures, None, tuple(failures))
    if index is None or index < 0 or index >= len(facts):
        failures.append("factual sentence is not bound to evidence")
        return SentenceCheck(text, False, index, tuple(failures))
    fact = facts[index]
    # Entity: naming a different known entity than the fact's blocks.
    # A capitalised proper name opening the sentence that is not the
    # fact's entity (and not a common finance word) also blocks, so a
    # single-fact answer cannot quietly switch company.
    opener = re.match(r"^([A-Z][A-Za-z]+)\b", text)
    common_openers = {
        "The",
        "This",
        "That",
        "Revenue",
        "Profit",
        "Net",
        "Gross",
        "Operating",
        "Cash",
        "Debt",
        "Margin",
        "In",
        "For",
        "It",
    }
    if (
        opener
        and opener.group(1) not in common_openers
        and fact.entity
        and opener.group(1).lower() not in fact.entity.lower()
    ):
        failures.append(
            f"entity mismatch: sentence names {opener.group(1)}, evidence is {fact.entity}"
        )
    for entity in known_entities:
        if entity.lower() in lowered and entity.lower() != fact.entity.lower():
            failures.append(f"entity mismatch: sentence names {entity}, evidence is {fact.entity}")
    if fact.entity and fact.entity.lower() not in lowered and known_entities:
        # A factual sentence in a multi-entity answer must name its entity.
        if len({e.lower() for e in known_entities}) > 1:
            failures.append("factual sentence does not name its entity")
    # Period: a year in the sentence must be the fact's period year.
    fact_year = fact.period[:4]
    for year in re.findall(r"\b(?:19|20)\d{2}\b", text):
        if fact_year and year != fact_year:
            failures.append(f"period mismatch: sentence says {year}, evidence is {fact.period}")
    # Direction/sign: wording and any signed number must agree with value.
    direction = _direction(text)
    if fact.value is not None and direction != 0 and fact.value != 0:
        # Direction words describe movement; a negative change value
        # with "rose" (or positive with "fell") is a sign mismatch.
        if (direction > 0) != (fact.value > 0) and "change" in lowered:
            failures.append("direction/sign mismatch with evidence value")
    # Unit/currency/magnitude.
    if "%" in text and fact.unit not in ("percent", "ratio"):
        failures.append(f"unit mismatch: percent shown for {fact.unit or 'unitless'} evidence")
    for symbol, currency in _CURRENCY_SYMBOLS.items():
        if symbol in text and fact.currency and currency != fact.currency:
            failures.append(
                f"currency mismatch: {symbol} shown, evidence currency is {fact.currency}"
            )
    if fact.value is not None:
        for scale_word, scale in _SCALES.items():
            scale_match = re.search(rf"([\d,]+(?:\.\d+)?)\s*{scale_word}\b", lowered)
            if scale_match:
                try:
                    stated = Decimal(scale_match.group(1).replace(",", "")) * scale
                except InvalidOperation:
                    continue
                expected = abs(fact.value)
                if expected == 0 or abs(stated - expected) > expected * Decimal("0.02"):
                    failures.append(f"magnitude mismatch: stated {scale_match.group(0)}")
    # Denominator/formula: "per X" or "divided by X" must match.
    denominator_match = re.search(
        r"(?:per|divided by)\s+([a-z' ]+?)(?:[.,;]|\s+in\s+\d{4}\b|$)", lowered
    )
    if denominator_match and fact.denominator:
        claimed = denominator_match.group(1).strip()
        if claimed and claimed not in fact.denominator.lower():
            failures.append(
                f"denominator mismatch: sentence says {claimed!r}, "
                f"evidence denominator is {fact.denominator!r}"
            )
    # Attribution: causal wording needs a sourced attribution kind.
    kind = sentence.attribution or classify_attribution(text)
    if causal_claim_in(text) and kind == "unsupported_causality":
        failures.append("unsupported causality: causal claim with no sourced attribution")
    if kind == "management_attribution" and not fact.source:
        failures.append("management attribution with no source evidence")
    return SentenceCheck(text, not failures, index, tuple(failures))


def verify_bound_sentences(
    sentences: list[BoundSentence],
    facts: list[EvidenceFact],
    *,
    known_entities: tuple[str, ...] = (),
) -> list[SentenceCheck]:
    """Verify every bound sentence, one result each, in order."""
    entities = known_entities or tuple(dict.fromkeys(fact.entity for fact in facts if fact.entity))
    return [_check_sentence(sentence, facts, entities) for sentence in sentences]
