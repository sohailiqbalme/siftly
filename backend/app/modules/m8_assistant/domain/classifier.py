"""Deterministic question classification (FR-12, M8-01).

Plain keyword/intent rules over the question text — no model decides
routing. Metric names come from `config/metrics.yaml` (the registry is
the single source of truth for names); the alias table below only adds
short forms users type (roe, p/e, fcf, ...). Longer phrases match first,
so "free cash flow margin" (MET-016) wins over "free cash flow"
(MET-015). A bare word such as "margin" matches every metric whose name
contains it. Urdu intent words are matched too; metric and rule matching
uses the English names and ids, because metric names stay unchanged
across languages (FR-17).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.core.config import load_domain_config
from app.modules.m8_assistant.domain.line_items import match_line_items
from app.modules.m8_assistant.domain.templates import metric_labels

Intent = Literal[
    "metric", "line_item", "finding", "comparison", "definition", "summary", "unmatched"
]

# Short forms users type for a metric, beyond its catalogue name.
_METRIC_ALIASES: dict[str, tuple[str, ...]] = {
    "MET-006": ("roe", "return on equity"),
    "MET-007": ("roa", "return on assets"),
    "MET-008": ("roic", "return on invested capital"),
    "MET-011": ("debt to equity",),
    "MET-012": ("debt to assets",),
    "MET-014": ("cash flow from operations", "operating cashflow"),
    "MET-015": ("fcf", "free cashflow"),
    "MET-020": ("p/e", "price to earnings", "pe ratio"),
    "MET-021": ("p/b", "price to book", "pb ratio"),
    "MET-022": ("ev/ebitda", "ev ebitda"),
    "MET-024": ("piotroski", "f-score", "f score"),
    "MET-025": ("altman", "z-score", "z score"),
    "MET-026": ("sloan", "accrual ratio"),
}

# Single words that, on their own, name a family of metrics (every
# catalogue metric whose name contains the word matches).
_BARE_WORD_FAMILIES: tuple[str, ...] = ("margin", "turnover", "growth")

_COMPARISON_WORDS: tuple[str, ...] = (
    "compare",
    "comparison",
    "versus",
    "vs",
    "peer",
    "peers",
    "median",
    "موازنہ",
    # Roman Urdu: "muqabla" (comparison), "peers se compare karo".
    "muqabla",
    "muqabla karo",
)

_DEFINITION_WORDS: tuple[str, ...] = (
    "what is",
    "what does",
    "define",
    "meaning of",
    "explain what",
    "how do you calculate",
    "how to calculate",
    "calculated",
    "formula for",
    "formula of",
    "formula",
    "کیا ہے",
    "کیا مطلب ہے",
    "فارمولا",
    # Roman Urdu: "kya hai" (what is), "kya hota hai" (what is it),
    # "ka matlab" (meaning of), "kaise calculate hota hai" (how is it
    # calculated), "samjhao" (explain to me).
    "kya hai",
    "kya hota hai",
    "kya hoti hai",
    "ka matlab",
    "matlab kya",
    "kaise calculate",
    "calculate kaise",
    "formula kya",
    "samjhao",
    "samjha do",
)

_SUMMARY_WORDS: tuple[str, ...] = (
    "summarise",
    "summarize",
    "summary",
    "overview",
    "latest filing",
    "latest filings",
    "explain the analysis",
    "explain this company",
    "خلاصہ",
    "جائزہ",
    "تازہ ترین فائلنگ",
    # Roman Urdu: "khulasa" (summary).
    "khulasa",
)

_FINDING_WORDS: tuple[str, ...] = ("risk", "finding", "findings", "خطرہ", "khatra")

_RULE_ID_PATTERN = re.compile(r"\bRULE-00[1-8]\b", re.IGNORECASE)
_METRIC_ID_PATTERN = re.compile(r"\bMET-0\d\d\b", re.IGNORECASE)
# A year counts as a period only in a period context: after a period
# preposition ("for 2024", "in 2023", "fiscal 2024", "FY2024"), or
# before a period noun ("2024 results"). A bare year never counts, so a
# citation or model name ("Altman, 1968", "Piotroski 2000") is not
# mistaken for the period the question asks about.
_YEAR_PATTERN = re.compile(
    r"(?:\bfor\b|\bin\b|\bof\b|\bfrom\b|\bduring\b|\byear\b|\bfy\b|\bfiscal\b)"
    r"\s*(19\d{2}|20\d{2})\b"
    r"|\bfy(19\d{2}|20\d{2})\b"
    r"|\b(19\d{2}|20\d{2})"
    r"\s+(results|figures|report|period|annual|quarterly|numbers|data)\b"
    # An ISO period-end date and the Urdu fiscal-year wording name the
    # period just as plainly (Urdu questions carry both).
    r"|\b(19\d{2}|20\d{2})-\d{2}-\d{2}\b"
    r"|(?:مالی سال|سال)\s*(19\d{2}|20\d{2})\b"
)


def _period_year(question: str) -> int | None:
    """Return the year the question asks about, or None when it names none.

    Only a year in a period context counts (see `_YEAR_PATTERN`).
    """
    match = _YEAR_PATTERN.search(question)
    if match is None:
        return None
    year = next(group for group in match.groups() if group is not None and group.isdigit())
    return int(year)


@dataclass(frozen=True)
class QuestionClassification:
    """What a question is asking about (module-local, not a shared contract)."""

    intent: Intent
    metric_ids: tuple[str, ...] = ()
    rule_ids: tuple[str, ...] = ()
    period_year: int | None = None
    line_item_keys: tuple[str, ...] = ()


def _metric_phrases() -> list[tuple[str, str]]:
    """All (phrase, metric id) pairs, longest phrase first.

    Catalogue names come from the registry; a trailing parenthetical
    such as "(FCF)" is stripped, because the short form lives in the
    alias table. Aliases add short forms.
    """
    cfg = load_domain_config("metrics.yaml")
    phrases: list[tuple[str, str]] = []
    urdu_labels = metric_labels("ur")
    for entry in cfg.get("metrics", []):
        metric_id = str(entry["id"])
        name = re.sub(r"\s*\([^)]*\)\s*$", "", str(entry["name"])).lower()
        phrases.append((name, metric_id))
        for alias in _METRIC_ALIASES.get(metric_id, ()):
            phrases.append((alias.lower(), metric_id))
        # A figure asked by its Urdu plain label routes like its
        # English name ("خالص منافع کا تناسب کیا ہے؟" is net margin).
        urdu_label = urdu_labels.get(metric_id)
        if urdu_label:
            phrases.append((urdu_label.lower(), metric_id))
    phrases.sort(key=lambda pair: len(pair[0]), reverse=True)
    return phrases


def _contains_word(lowered: str, word: str) -> bool:
    """Return True when `word` appears as a whole word or phrase."""
    return re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", lowered) is not None


def _contains_word_or_plural(lowered: str, word: str) -> bool:
    """Return True when `word` (or its plural) appears as a whole word."""
    return re.search(r"(?<!\w)" + re.escape(word) + r"s?(?!\w)", lowered) is not None


def _blank_phrase(lowered: str, phrase: str) -> str:
    """Blank out every occurrence of `phrase` so shorter phrases inside it cannot match."""
    pattern = re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)")
    return pattern.sub(lambda match: " " * len(match.group(0)), lowered)


def _match_metrics(lowered: str, phrases: list[tuple[str, str]]) -> tuple[str, ...]:
    """Return the catalogue metric ids named in the question, in order.

    `phrases` is the catalogue phrase list built once per classification
    by the caller, longest phrase first.
    """
    matched: list[str] = []
    remaining = lowered
    known_ids = {metric_id for _, metric_id in phrases}
    for match in _METRIC_ID_PATTERN.finditer(lowered):
        metric_id = match.group(0).upper()
        if metric_id in known_ids and metric_id not in matched:
            matched.append(metric_id)
    for phrase, metric_id in phrases:
        if metric_id in matched:
            continue
        if _contains_word(remaining, phrase):
            matched.append(metric_id)
            remaining = _blank_phrase(remaining, phrase)
    if matched:
        return tuple(matched)
    for word in _BARE_WORD_FAMILIES:
        if not _contains_word_or_plural(lowered, word):
            continue
        for phrase, metric_id in phrases:
            if word in phrase.split() and metric_id not in matched:
                matched.append(metric_id)
    # Bare-word matches are reported in catalogue order, not phrase order.
    return tuple(sorted(matched))


def _match_rules(lowered: str) -> tuple[str, ...]:
    """Return the rule ids named in the question, in order.

    A bare "findings" question names no rule id, so it returns empty —
    the caller then loads all latest findings.
    """
    found = [match.group(0).upper() for match in _RULE_ID_PATTERN.finditer(lowered)]
    return tuple(dict.fromkeys(found))


def _has_rule_words(lowered: str) -> bool:
    """Return True when the question names a rule or asks about findings."""
    return bool(_RULE_ID_PATTERN.search(lowered)) or any(
        _contains_word_or_plural(lowered, word) for word in _FINDING_WORDS
    )


def _has_definition_word(lowered: str) -> bool:
    """Return True when the question asks what something means.

    "What is the <metric>" asks for the value, not the meaning — so
    "what is" counts only when it is not "what is the". "What is the
    meaning of <metric>" still counts, via "meaning of".
    """
    for word in _DEFINITION_WORDS:
        if word == "what is" and _contains_word(lowered, "what is the"):
            continue
        if _contains_word(lowered, word):
            return True
    return False


def classify_question(question: str) -> QuestionClassification:
    """Classify a question into an intent with its relevant ids and period.

    Precedence: a comparison word always means `comparison` (carrying any
    metric ids named, so "compare the net margin with peers" compares
    MET-005); a definition word plus a metric/rule match is `definition`;
    a metric match is `metric`; a reported line item named with no
    metric match is `line_item` ("what was the revenue" — but "revenue
    growth" and "net margin" stay metric questions, because the metric
    match wins); a rule match is `finding`; a summary word is
    `summary`; anything else is `unmatched`.
    """
    lowered = question.lower()
    period_year = _period_year(lowered)
    metric_ids = _match_metrics(lowered, _metric_phrases())
    rule_ids = _match_rules(lowered)
    if any(_contains_word(lowered, word) for word in _COMPARISON_WORDS):
        return QuestionClassification(
            intent="comparison",
            metric_ids=metric_ids,
            rule_ids=rule_ids,
            period_year=period_year,
        )
    if _has_definition_word(lowered) and (metric_ids or rule_ids or _has_rule_words(lowered)):
        return QuestionClassification(
            intent="definition",
            metric_ids=metric_ids,
            rule_ids=rule_ids,
            period_year=period_year,
        )
    if metric_ids:
        return QuestionClassification(
            intent="metric", metric_ids=metric_ids, period_year=period_year
        )
    if _has_rule_words(lowered):
        return QuestionClassification(intent="finding", rule_ids=rule_ids, period_year=period_year)
    line_item_keys = match_line_items(question)
    if line_item_keys:
        return QuestionClassification(
            intent="line_item", period_year=period_year, line_item_keys=line_item_keys
        )
    if any(_contains_word(lowered, word) for word in _SUMMARY_WORDS):
        return QuestionClassification(intent="summary", period_year=period_year)
    return QuestionClassification(intent="unmatched", period_year=period_year)
