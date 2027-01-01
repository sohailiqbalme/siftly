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
from app.modules.m8_assistant.domain import concepts
from app.modules.m8_assistant.domain.concepts import AnswerKind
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
    "MET-005": ("profit margin", "munafa margin", "منافع کا تناسب"),
    "MET-009": ("liquidity ratio",),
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
# catalogue metric whose name contains the word matches). Bare
# "turnover" is not a family: as an amount it is revenue, and an
# unqualified "turnover ratio" clarifies (see concepts).
_BARE_WORD_FAMILIES: tuple[str, ...] = ("margin", "growth")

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
    "کیا ہوتا ہے",
    "کیا ہوتی ہے",
    "کسے کہتے ہیں",
    "تعریف",
    "سمجھائیں",
    "وضاحت کریں",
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
    r"|\b(19\d{2}|20\d{2})\s+(?:کے|کی)\s+\S+"
    # "year ended September 2024" / "quarter ended 31 December 2024":
    # the month (and optional day) sits between the period word and
    # the year, so the plain preposition rule above misses it.
    r"|\b(?:ended|ending|september|december|march|june|january|february|april|may|"
    r"july|august|october|november)\s+(?:\d{1,2}\s+)?(19\d{2}|20\d{2})\b"
    # Month-year adjacency in either order, hyphenated or not, and
    # a quarter named with its year ("June quarter 2024",
    # "2024 June quarter", "جون 2024 کی سہ ماہی").
    r"|\b(?:january|february|march|april|may|june|july|august|september|october|"
    r"november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)"
    r"[\s\-/,]+(19\d{2}|20\d{2})\b"
    r"|\b(19\d{2}|20\d{2})[\s\-/,]+(?:january|february|march|april|may|june|july|"
    r"august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|"
    r"sept|oct|nov|dec)\b"
    r"|\bquarter\s+(19\d{2}|20\d{2})\b"
    r"|(?:جنوری|فروری|مارچ|اپریل|مئی|جون|جولائی|اگست|ستمبر|اکتوبر|نومبر|دسمبر)"
    r"[\s\-/,]+(19\d{2}|20\d{2})\b"
    r"|\b(19\d{2}|20\d{2})[\s\-/,]+"
    r"(?:جنوری|فروری|مارچ|اپریل|مئی|جون|جولائی|اگست|ستمبر|اکتوبر|نومبر|دسمبر)"
)

# Explicit period type: an annual/full-year question must never be
# answered from a quarterly slice and vice versa. Unspecified stays
# None; selection then prefers the annual figure (see api.py).
_ANNUAL_WORDS = (
    "annual",
    "full year",
    "full-year",
    "full financial year",
    "financial year",
    "year ended",
    "year ending",
    "fiscal year",
    "سالانہ",
    "پورا سال",
    "پورا مالی سال",
    "پورے سال",
    "مالی سال",
    "saalana",
    "poora saal",
    "mukammal saal",
    "twelve months",
    "12 months",
    "barah mahine",
    "barah mah",
    "بارہ مہینے",
    "بارہ ماہ",
)
_QUARTERLY_WORDS = (
    "quarter",
    "quarterly",
    "three months",
    "سہ ماہی",
    "تین ماہ",
    "تین مہینے",
    "seh mahi",
    "teen mah",
    "teen mahine",
    "3 months",
    "latest quarter",
    "آخری سہ ماہی",
    "aakhri seh mahi",
)

_MONTHS: tuple[tuple[int, tuple[str, ...]], ...] = (
    (1, ("january", "jan", "جنوری")),
    (2, ("february", "feb", "فروری")),
    (3, ("march", "mar", "مارچ")),
    (4, ("april", "apr", "اپریل")),
    (5, ("may", "مئی")),
    (6, ("june", "jun", "جون")),
    (7, ("july", "jul", "جولائی")),
    (8, ("august", "aug", "اگست")),
    (9, ("september", "sept", "sep", "ستمبر")),
    (10, ("october", "oct", "اکتوبر")),
    (11, ("november", "nov", "نومبر")),
    (12, ("december", "dec", "دسمبر")),
)


def _period_month(question: str) -> int | None:
    """The explicitly named period-end month, or None.

    A month counts only in a period context ("quarter ending June
    2024", "June quarter", "year ended September 2024", "in June
    2024"), so a modal "may" or a verb "march" is never a period.
    The named month then selects that period end exactly: a June
    quarter must never be answered from the December quarter.
    """
    lowered = question.lower()
    for month, names in _MONTHS:
        for name in names:
            pattern = (
                r"(?:quarter|ended|ending|month of|in|for|of)\s+"
                r"(?:\d{1,2}\s+)?" + re.escape(name) + r"(?!\w)"
                r"|(?<!\w)" + re.escape(name) + r"[\s\-/]+(?:quarter|\d{4}\b)"
                r"|(?:ended|ending)\s+\d{1,2}\s+" + re.escape(name) + r"(?!\w)"
                # Urdu parity: "جون والی سہ ماہی", "2024 کے جون والی",
                # "سہ ماہی جو جون میں ختم ہوئی" name the same period
                # end as "June quarter" and must select it exactly,
                # never the latest (December) quarter.
                r"|(?<!\w)" + re.escape(name) + r"\s+(?:والی|والا|میں|کی|کے|تک|پر)(?!\w)"
                r"|(?:کے|کی|کا|سہ ماہی)\s+(?:\d{4}\s+)?" + re.escape(name) + r"(?!\w)"
                r"|سہ ماہی\s+جو\s+" + re.escape(name) + r"(?!\w)"
                # Roman Urdu parity: "June wali seh mahi", "June ki
                # quarter", "seh mahi jo June mein khatam hui".
                r"|(?<!\w)" + re.escape(name) + r"\s+(?:wali|wala|ki|ke|mein|tak)\b"
                r"|(?:seh mahi|quarter)\s+(?:jo\s+)?" + re.escape(name) + r"(?!\w)"
                # Year-month adjacency in either order ("2024 June
                # quarter", "2024 جون سہ ماہی") names the same
                # period end.
                r"|\b\d{4}[\s\-/,]+" + re.escape(name) + r"(?!\w)"
                r"|(?<!\w)" + re.escape(name) + r"[\s\-/,]+\d{4}\b"
            )
            if re.search(pattern, lowered):
                return month
    return None


_PERIOD_NEGATIONS = ("not", "no", "never", "rather than", "instead of", "نہیں", "نہ", "nahi", "na")


def _period_type(question: str) -> str | None:
    """The explicitly requested period type, or None when unspecified.

    A negated period is not requested: "annual, not the quarter" is
    annual and "the quarter, not the full year" is quarterly, in
    English, Urdu script (postposed نہیں) and Roman Urdu (nahi).
    Only non-negated mentions decide; both types genuinely asked
    keeps the established quarterly precedence.
    """
    lowered = question.lower()
    mentions: list[tuple[int, str, bool]] = []
    for period_type, words in (("quarterly", _QUARTERLY_WORDS), ("annual", _ANNUAL_WORDS)):
        for word in words:
            for match in re.finditer(r"(?<!\w)" + re.escape(word) + r"(?!\w)", lowered):
                before = lowered[: match.start()].strip().split()[-4:]
                after = lowered[match.end() :].strip().split()[:2]
                negated = (
                    (
                        any(token in _PERIOD_NEGATIONS for token in before[-3:])
                        or "rather than" in " ".join(before)
                        or "instead of" in " ".join(before)
                    )
                    and "only" not in before
                ) or any(token.strip(".,؟?،") in ("نہیں", "nahi") for token in after[:1])
                mentions.append((match.start(), period_type, negated))
    asked = {period_type for _, period_type, negated in mentions if not negated}
    if "quarterly" in asked and "annual" in asked:
        # Contrast with one side negated is handled above; a genuine
        # both-types question keeps quarterly precedence.
        return "quarterly"
    if asked:
        return next(iter(asked))
    return None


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
    # What kind of answer the user needs (definition, value, product
    # help, follow-up, ...) and the canonical concepts named. Routing
    # keys off these first; `intent` stays for the legacy paths.
    answer_kind: AnswerKind = "unmatched"
    concept_ids: tuple[str, ...] = ()
    # Explicitly requested period type ("annual"/"quarterly"), if any.
    period_type: str | None = None
    # Explicitly named period-end month (1-12), if any.
    period_month: int | None = None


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
    """Return True when `word` appears as a whole word or phrase.

    Urdu phrases tolerate attached plural/oblique suffixes
    (کمپنی → کمپنیوں, حصص دار → حصص داروں).
    """
    return _compiled_word(word).search(lowered) is not None


_WORD_PATTERN_CACHE: dict[str, re.Pattern[str]] = {}


def _compiled_word(word: str) -> re.Pattern[str]:
    pattern = _WORD_PATTERN_CACHE.get(word)
    if pattern is None:
        suffix = r"(?:وں|اں|یں|ؤں)?" if re.search(r"[\u0600-\u06FF]", word) else ""
        body = re.escape(word).replace(r"\ ", r"[\s\-]+")
        pattern = re.compile(r"(?<!\w)" + body + suffix + r"(?!\w)")
        _WORD_PATTERN_CACHE[word] = pattern
    return pattern


def _contains_word_or_plural(lowered: str, word: str) -> bool:
    """Return True when `word` (or its plural) appears as a whole word."""
    return re.search(r"(?<!\w)" + re.escape(word) + r"s?(?!\w)", lowered) is not None


def _blank_phrase(lowered: str, phrase: str) -> str:
    """Blank out every occurrence of `phrase` so shorter phrases inside it cannot match."""
    return _compiled_word(phrase).sub(lambda match: " " * len(match.group(0)), lowered)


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


_MEANING_WORDS = (
    "meaning of",
    "what does",
    "define",
    "definition",
    "formula",
    "explain what",
    "how do you calculate",
    "how to calculate",
    "calculated",
    "کیا مطلب",
    "مطلب کیا",
    "کیا ہوتا ہے",
    "کیا ہوتی ہے",
    "کسے کہتے ہیں",
    "تعریف",
    "سمجھائیں",
    "وضاحت کریں",
    "فارمولا",
    "ka matlab",
    "matlab kya",
    "kya hota hai",
    "kya hoti hai",
    "kaise calculate",
    "calculate kaise",
    "samjhao",
    "samjha do",
)
_AMOUNT_WORDS = (
    "how much",
    "how many",
    "kitna",
    "kitni",
    "کتنا",
    "کتنی",
    "value",
    "worth",
    "both figures",
    "both amounts",
    "qeemat kitni",
)


def _has_meaning_word(lowered: str) -> bool:
    """Explicit meaning/formula intent, distinct from bare "what is"."""
    if any(_contains_word(lowered, word) for word in _MEANING_WORDS):
        return True
    return bool(re.search(r"\bwhat does\b.*\bmean\b", lowered))


def _has_amount_word(lowered: str) -> bool:
    """Amount/value intent ("how much", kitna, کتنا, worth)."""
    return any(_contains_word(lowered, word) for word in _AMOUNT_WORDS)


def _numeric_comparison_wording(lowered: str) -> bool:
    """True when a comparison asks for figures and their gap.

    "Both figures and the gap" / "by how much" is a value
    comparison of two reported figures, not a definition of how
    the concepts differ.
    """
    return _has_amount_word(lowered) or any(
        _contains_word(lowered, word)
        for word in (
            "both",
            "gap",
            "more than",
            "less than",
            "farq kitna",
            "kitna farq",
            "kitna zyada",
            "kitna kam",
            "فرق کتنا",
            "کتنا زیادہ",
            "کتنا کم",
        )
    )


def classify_question(question: str) -> QuestionClassification:
    """Classify a question into an intent, answer kind and concepts.

    Precedence resolves meaning before generic tokens: product help,
    reference/language follow-ups and the profit-versus-cash mechanism
    need no company; a difference between two named concepts is a
    concept comparison, not a peer comparison; "cash operations
    generated" is the operating cash flow while "cash on hand" is the
    balance and a broad "cash flows" asks for the flow summary; a
    possessive ("my net margin") asks for the selected company's
    value, while a bare "what is net margin" asks for the definition.
    Peer comparison, definition, metric, finding, line-item and
    summary keep their established precedence after that.
    """
    lowered = question.lower()
    period_year = _period_year(lowered)
    period_type = _period_type(question)
    period_month = _period_month(question)
    metric_ids = _match_metrics(lowered, _metric_phrases())
    # A margin named by qualifier + margin word in any language
    # ("خالص منافع مارجن") is that margin metric; it replaces any
    # bare-word margin family the catalogue match may have produced.
    margin_ids = concepts.margin_metric_ids(question)
    if margin_ids:
        # Replace only other margin-family matches (a bare "margin"
        # family); a second named metric ("net margin and ROE")
        # stays asked.
        margin_family = {"MET-003", "MET-004", "MET-005", "MET-016"}
        metric_ids = tuple(
            dict.fromkeys(
                [m for m in metric_ids if m not in margin_family or m in margin_ids]
                + list(margin_ids)
            )
        )
    rule_ids = _match_rules(lowered)
    line_keys = match_line_items(question)
    line_concepts = concepts.match_line_concepts(question)
    # Action/meaning paraphrases ("cash came in from operations",
    # "operations se kitni cash aayi", "sell in total") resolve to
    # their concept before generic tokens can claim them.
    for concept_id in concepts.action_concepts(question):
        if concept_id not in line_concepts:
            line_concepts = (*line_concepts, concept_id)
    # Meaning resolution before generic tokens: a paraphrase's
    # ingredient words ("sales", "profit", "cash") are not the
    # answer. Semantic metrics join the named metrics; semantic
    # lines join the line concepts/keys; generic ingredient lines
    # are suppressed unless explicitly named by catalogue name
    # ("net income and profit per share" asks for both).
    semantic = concepts.semantic_concepts(question)
    if semantic:
        semantic_metrics = tuple(c for c in semantic if c.startswith("MET-"))
        semantic_lines = tuple(c for c in semantic if not c.startswith("MET-"))
        # A bare family word inside a paraphrase ("turnover" in a
        # margin-by-turnover question) is not also asked: only
        # metrics named by a catalogue phrase/alias/label survive
        # beside the semantic resolution.
        phrase_pairs = _metric_phrases()
        explicitly_named = {
            metric_id for phrase, metric_id in phrase_pairs if _contains_word(lowered, phrase)
        }
        metric_ids = tuple(m for m in metric_ids if m in explicitly_named)
        metric_ids = tuple(dict.fromkeys([*semantic_metrics, *metric_ids]))
        explicit_lines = {
            key
            for key, names in (
                ("revenue", ("revenue", "total revenue")),
                ("net_income", ("net income", "net profit", "خالص آمدنی")),
                (
                    "cash_and_equivalents",
                    (
                        "cash balance",
                        "bank balance",
                        "liquid funds",
                        "cash on hand",
                        "cash held",
                        "held at year end",
                        "cash in the bank",
                        "cash in bank",
                        "sitting in the bank",
                        "in the bank at",
                        "bank at year end",
                        "year-end bank",
                        "closing cash",
                        "ending cash",
                        "نقدی موجود",
                        "بینک میں نقدی",
                        "بینک میں موجود",
                        "سال کے آخر میں نقدی",
                    ),
                ),
            )
            if any(_contains_word(lowered, name) for name in names)
        }
        generic = {"revenue", "net_income", "cash", "cash_and_equivalents"}
        if "dividends_per_share" in semantic:
            # Per-share dividend is not also the total paid line.
            generic.add("dividends_paid")
        line_concepts = tuple(c for c in line_concepts if c not in generic or c in explicit_lines)
        line_keys = tuple(k for k in line_keys if k not in generic or k in explicit_lines)
        if concepts.has_subtract_wording(question) and {"gross_profit", "net_income"} & set(
            semantic
        ):
            # X-minus-Y arithmetic: the operand lines (sales, cost
            # of goods sold) are ingredients, not also asked.
            operands = {"revenue", "cost_of_goods_sold"}
            line_concepts = tuple(c for c in line_concepts if c not in operands)
            line_keys = tuple(k for k in line_keys if k not in operands)
        for concept_id in semantic_lines:
            if concept_id not in line_concepts:
                line_concepts = (*line_concepts, concept_id)
            if concept_id not in line_keys:
                line_keys = (*line_keys, concept_id)
    if margin_ids:
        # The profit line inside a margin phrase is not also asked.
        line_concepts = tuple(c for c in line_concepts if c not in ("net_income", "cash"))
        line_keys = tuple(k for k in line_keys if k != "net_income")
    # The generic "cash" concept never rides along with a specific
    # cash-flow metric: the flow and the balance are different things.
    if any(mid in metric_ids for mid in ("MET-014", "MET-015", "MET-016")):
        line_concepts = tuple(c for c in line_concepts if c != "cash")
    concept_ids = tuple(dict.fromkeys([*metric_ids, *line_concepts, *line_keys]))

    def make(intent: Intent, kind: AnswerKind, **overrides: object) -> QuestionClassification:
        fields: dict[str, object] = {
            "intent": intent,
            "metric_ids": metric_ids,
            "rule_ids": rule_ids,
            "period_year": period_year,
            "answer_kind": kind,
            "concept_ids": concept_ids,
            "period_type": period_type,
            "period_month": period_month,
        }
        fields.update(overrides)
        return QuestionClassification(**fields)  # type: ignore[arg-type]

    if concepts.is_product_help(question):
        return make("unmatched", "product_help", metric_ids=(), line_item_keys=())
    if concepts.is_reference_followup(question):
        if (metric_ids or line_keys) and not any(
            _contains_word(lowered, word)
            for word in ("book", "page", "formula", "kitab", "safha", "کتاب", "صفحہ", "فارمولا")
        ):
            # A named figure's source is its filing locator, not a
            # methodology reference.
            intent_named: Intent = "metric" if metric_ids else "line_item"
            return make(intent_named, "source_of_value", line_item_keys=line_keys)
        return make("unmatched", "reference_followup")
    if concepts.is_language_followup(question):
        return make("unmatched", "language_followup")
    if concepts.is_profit_cash_explanation(question):
        return make(
            "unmatched",
            "concept_explanation",
            metric_ids=(),
            line_item_keys=(),
            concept_ids=("net_income", "operating_cash_flow", "cash_and_equivalents"),
        )
    # Peer comparison needs an explicit peer/compare-companies
    # trigger; a generic comparison word ("compared with sales",
    # "فروخت کے مقابلے میں", "farokht ke muqable mein") compares
    # two figures of the same company and never invents a cohort.
    peer_wording = concepts.has_explicit_peer_trigger(question)
    # Anchor a peer topic question to its headline metric up front,
    # so the derived-framing gate below sees the resolved metric
    # ("profitability compared with peer companies") instead of
    # clarifying, and the answer is never an all-metric dump.
    if peer_wording and (
        not metric_ids
        or set(metric_ids) <= {"MET-003", "MET-004", "MET-005", "MET-016"}
        and len(metric_ids) > 1
    ):
        # A bare margin-family match ("margins") is not an asked
        # set of metrics in a peer question: the qualified anchor
        # ("final margins" -> net) replaces the family.
        anchor = concepts.peer_anchor_metric_ids(question)
        if anchor:
            family = set(metric_ids) - set(anchor)
            metric_ids = anchor
            concept_ids = tuple(
                dict.fromkeys([*anchor, *[c for c in concept_ids if c not in family]])
            )
    # Sibling margin qualifiers with a difference word name the two
    # margins even when "margin" itself is omitted ("how is gross
    # different from operating?"): a concept comparison, never a
    # demand for a company.
    if concepts.has_difference_wording(question) and not peer_wording and not metric_ids:
        sibling = tuple(
            metric_id
            for metric_id, qualifiers in (
                ("MET-003", ("gross", "majmooi", "مجموعی")),
                ("MET-004", ("operating", "عملی", "آپریٹنگ")),
                ("MET-005", ("net", "khalis", "خالص")),
            )
            if any(_contains_word(lowered, word) for word in qualifiers)
        )
        if len(sibling) >= 2:
            metric_ids = sibling
            concept_ids = tuple(dict.fromkeys([*sibling, *concept_ids]))
    if "days_sales" in concepts.derived_cues(question):
        # A days-of-sales/dues figure has no catalogue formula; it
        # clarifies before any two-figure numeric comparison can
        # substitute the receivables/revenue lines inside it.
        return make("unmatched", "clarification", metric_ids=(), line_item_keys=(), concept_ids=())
    if (
        ("operating_cash_flow" in line_concepts or "MET-014" in metric_ids)
        and ("cash_and_equivalents" in line_concepts or "cash_and_equivalents" in line_keys)
        and not peer_wording
        and _numeric_comparison_wording(lowered)
    ):
        pair = ("cash_and_equivalents", "operating_cash_flow")
        return make("line_item", "value", metric_ids=(), line_item_keys=pair, concept_ids=pair)
    # Two reported lines compared numerically ("receivables versus
    # cash in the bank, by how much") show both figures; "versus"
    # alone does not make it a peer comparison.
    if (
        not peer_wording
        and _numeric_comparison_wording(lowered)
        and len(line_keys) >= 2
        and not metric_ids
    ):
        return make("line_item", "value", line_item_keys=line_keys[:2], concept_ids=line_keys[:2])
    named_concepts = [c for c in concept_ids if c != "cash"]
    pronoun_referent = bool(re.search(r"\b(?:it|that|this)\b", lowered))
    # A margin asked against its sales denominator ("net profit
    # compared with sales, what percent") is that margin's value,
    # not a definition of how two concepts differ.
    margin_against_sales = bool(
        set(metric_ids) & {"MET-003", "MET-004", "MET-005", "MET-016"}
    ) and any(
        _contains_word(lowered, word)
        for word in ("percent", "percentage", "%", "share", "تناسب", "tanasub", "فیصد")
    )
    if (
        concepts.has_difference_wording(question)
        and not peer_wording
        and not margin_against_sales
        and not _numeric_comparison_wording(lowered)
        and (len(named_concepts) >= 2 or (len(named_concepts) == 1 and pronoun_referent))
    ):
        # Order concepts as the user named them, not by phrase length.
        def _position(concept_id: str) -> int:
            names = [concept_id.lower().replace("_", " ")]
            names.extend(_METRIC_ALIASES.get(concept_id, ()))
            found = [lowered.find(name) for name in names if lowered.find(name) >= 0]
            return min(found) if found else len(lowered)

        if all(_position(c) < len(lowered) for c in named_concepts):
            named_concepts = sorted(named_concepts, key=_position)
        return make(
            "definition",
            "concept_comparison",
            line_item_keys=tuple(k for k in line_keys if k in named_concepts),
            concept_ids=tuple(named_concepts),
        )
    if concepts.ambiguous_derived_question(
        question, resolved=(*metric_ids, *line_keys, *line_concepts)
    ):
        # Universal semantic gate: a derived-figure framing whose
        # mechanism cannot be resolved exactly clarifies/fails
        # closed, never an ingredient line (revenue, net income,
        # cash balance) and never an unrelated named metric.
        return make("unmatched", "clarification", metric_ids=(), line_item_keys=(), concept_ids=())
    if _has_meaning_word(lowered) and (metric_ids or line_keys or line_concepts):
        # Meaning/formula intent is a definition for metrics and
        # reported-line concepts alike (inventory, DPS, depreciation,
        # ROE by paraphrase), unless a company/period amount is also
        # asked. Bare "what is <line>" stays a value with a company
        # and a definition without one (standalone path).
        company_or_period = (
            period_year is not None
            or period_type is not None
            or period_month is not None
            or concepts.has_possessive_value_wording(question)
            or any(
                _contains_word(lowered, word)
                for word in ("for this company", "is company ke liye", "اس کمپنی کے لیے")
            )
        )
        if not company_or_period:
            targets = tuple(dict.fromkeys([*metric_ids, *[c for c in concept_ids if c != "cash"]]))
            return make(
                "definition",
                "definition",
                line_item_keys=tuple(k for k in line_keys if k in targets),
                concept_ids=targets,
            )
    if concepts.is_source_of_value(question) and (metric_ids or line_keys):
        intent: Intent = "metric" if metric_ids else "line_item"
        return make(intent, "source_of_value", line_item_keys=line_keys)
    # Cash minimal pair: balance held and flow generated are two
    # distinct figures; both are shown, neither duplicated.
    if ("operating_cash_flow" in line_concepts or "MET-014" in metric_ids) and (
        "cash_and_equivalents" in line_concepts or "cash_and_equivalents" in line_keys
    ):
        pair = ("cash_and_equivalents", "operating_cash_flow")
        return make(
            "line_item",
            "value",
            metric_ids=(),
            line_item_keys=pair,
            concept_ids=pair,
        )
    # Cash semantics: action/meaning phrases win over the bare token.
    if "operating_cash_flow" in line_concepts and not any(
        mid in metric_ids for mid in ("MET-015", "MET-016")
    ):
        return make(
            "metric",
            "value",
            metric_ids=tuple(dict.fromkeys(["MET-014", *metric_ids])),
            line_item_keys=(),
            concept_ids=tuple(dict.fromkeys(["MET-014", *concept_ids])),
        )
    if (
        "cash_and_equivalents" in line_concepts
        and not metric_ids
        and set(line_keys) <= {"cash_and_equivalents"}
    ):
        return make(
            "line_item",
            "value",
            line_item_keys=("cash_and_equivalents",),
            concept_ids=("cash_and_equivalents",),
        )
    if concepts.is_broad_cash_flow(question) and not metric_ids:
        # A general cash-flow question summarises the flows; it is
        # never answered with the cash balance line.
        return make(
            "unmatched",
            "topic",
            line_item_keys=(),
            concept_ids=("MET-014", "MET-015", "MET-016"),
        )
    if "earnings_per_share" in line_concepts and not metric_ids:
        # EPS is a derived per-share figure (net income / shares).
        # "What are earnings per share?" with a company asks its
        # value; a meaning question stays a definition.
        if _has_definition_word(lowered) and any(
            _contains_word(lowered, word)
            for word in ("meaning of", "define", "کیا مطلب ہے", "ka matlab", "matlab kya")
        ):
            return make(
                "definition",
                "definition",
                line_item_keys=(),
                concept_ids=("earnings_per_share",),
            )
        return make(
            "line_item",
            "value",
            line_item_keys=tuple(dict.fromkeys(["earnings_per_share", *line_keys])),
            concept_ids=tuple(dict.fromkeys(["earnings_per_share", *concept_ids])),
        )
    if peer_wording:
        if not metric_ids:
            # Anchor a topic peer question to its headline metric so
            # the answer is that metric against peers, never an
            # all-metric dump starting with an unrelated figure.
            anchor = concepts.peer_anchor_metric_ids(question)
            if anchor:
                return make(
                    "comparison",
                    "peer_comparison",
                    metric_ids=anchor,
                    concept_ids=tuple(dict.fromkeys([*anchor, *concept_ids])),
                )
            specific = [c for c in concept_ids if c != "cash"]
            if specific:
                # A peer question naming a specific figure that no
                # peer metric anchors clarifies; it never dumps
                # every compared metric as if that were the answer.
                return make(
                    "unmatched", "clarification", metric_ids=(), line_item_keys=(), concept_ids=()
                )
        return make("comparison", "peer_comparison")
    if _has_definition_word(lowered) and (metric_ids or rule_ids or _has_rule_words(lowered)):
        if metric_ids and (
            _has_amount_word(lowered)
            or period_year is not None
            or period_type is not None
            or period_month is not None
        ):
            # "What is ROE in 2024 / how much is ROE" asks the value;
            # bare "what is ROE" above stays the definition.
            return make("metric", "value")
        phrases = tuple(phrase for phrase, mid in _metric_phrases() if mid in metric_ids)
        if metric_ids and concepts.has_possessive_value_wording(question, phrases):
            return make("metric", "value")
        # "What is <company> net margin?" names a subject before the
        # metric: that asks for that company's value, not a definition.
        subject = re.match(r"\s*what (?:is|was) ([a-z0-9&.' -]+?)\s*$", lowered.rstrip("?"))
        if subject and metric_ids:
            words = subject.group(1).split()
            metric_words = {word for phrase in phrases for word in phrase.split()}
            lead = [w for w in words if w not in metric_words]
            # Reconstruct: words before the metric phrase starts.
            for phrase in sorted(phrases, key=len, reverse=True):
                if subject.group(1).endswith(phrase):
                    lead = subject.group(1)[: -len(phrase)].split()
                    break
            if (
                lead
                and not any(w in ("meaning", "definition") for w in lead)
                and any(w not in ("the", "a", "an") for w in lead)
            ):
                return make("metric", "value")
        return make("definition", "definition")
    if metric_ids:
        return make("metric", "value")
    # A named reported line asked by paraphrase ("bottom-line profit",
    # "sell in total") is that line's value, like its catalogue name.
    named_lines = tuple(
        c for c in line_concepts if c in ("revenue", "net_income") and c not in line_keys
    )
    if named_lines and not line_keys:
        return make(
            "line_item",
            "value",
            line_item_keys=named_lines[:1],
            concept_ids=named_lines[:1],
        )
    if _has_rule_words(lowered):
        return make("finding", "finding")
    if line_keys:
        return make("line_item", "value", line_item_keys=line_keys)
    if any(_contains_word(lowered, word) for word in _SUMMARY_WORDS):
        return make("summary", "summary")
    return make("unmatched", "unmatched")
