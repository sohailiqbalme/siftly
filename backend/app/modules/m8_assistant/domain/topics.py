"""Company-topic detection for distinct assistant answers (P08-002, P09-035).

One job: name the company topic a question asks about — profit, debt,
cash flow, valuation, dividends, or sources — in English, Urdu script
and Roman Urdu, so each topic gets its own evidence-bound answer
instead of one generic knowledge paragraph. Detection is plain
phrase matching; it states no figure and decides no advice. A named
metric ("debt to equity", "dividend yield") stays a metric question:
the caller only consults topics when no metric was named, or when the
question asks about the topic as a whole ("how much debt", "does it
pay dividends", "show the sources").
"""

from __future__ import annotations

import re
from typing import Literal

Topic = Literal["profit", "debt", "cash_flow", "valuation", "dividends", "sources"]

# Ordered: sources first ("show the source filing for that figure"
# must not become a profit answer), then the money topics. Phrases
# are whole-word matched on the lowered question.
_TOPIC_PHRASES: tuple[tuple[Topic, tuple[str, ...]], ...] = (
    (
        "sources",
        (
            "show the source",
            "show sources",
            "where did these numbers come from",
            "where did this number come from",
            "where do these numbers come from",
            "what is the source",
            "source filing",
            "original filing",
            "show evidence",
            "saboot dikhao",
            "source dikhao",
            "ماخذ دکھائیں",
            "اصل فائلنگ",
            "شواہد دکھائیں",
        ),
    ),
    (
        "dividends",
        (
            "dividend",
            "dividends",
            "payout",
            "منافع حصص",
            "ڈیویڈنڈ",
        ),
    ),
    (
        "cash_flow",
        (
            "cash flows",
            "cash flow",
            "cashflows",
            "cashflow",
            "cash generated",
            "نقد بہاؤ",
            "cash flow kaisa",
        ),
    ),
    (
        "debt",
        (
            "how much debt",
            "debt does",
            "debt situation",
            "borrowings",
            "borrowing",
            "qarz kitna",
            "qarz ki surat",
            "قرض کتنا",
            "قرض کی صورتحال",
            # Owing lenders/banks is the debt topic asked by meaning.
            "owe its lenders",
            "owe the lenders",
            "owe lenders",
            "owes its lenders",
            "owed to lenders",
            "borrowed from banks",
            "borrowed from lenders",
            "قرض خواہوں کو",
            "lenders ko kitna dena",
            "bankon ka qarz",
        ),
    ),
    (
        "valuation",
        (
            "valuation",
            "overvalued",
            "undervalued",
            "is it expensive",
            "is the share expensive",
            "قیمت کا جائزہ",
        ),
    ),
    (
        "profit",
        (
            "profitable",
            "is it profitable",
            "profit kaisa",
            "منافع بخش",
        ),
    ),
)

# Bare "debt"/"qarz"/"قرض" names the debt topic only when the
# question is not naming a debt metric (the caller checks metric
# matches first) and not asking a definition ("what is debt" with no
# company is education; with a company it asks for the figures).
_BARE_DEBT = ("debt", "qarz", "قرض")


def _contains(lowered: str, phrase: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", lowered) is not None


def detect_topic(question: str) -> Topic | None:
    """The company topic the question asks about, or None."""
    lowered = question.lower()
    for topic, phrases in _TOPIC_PHRASES:
        if any(_contains(lowered, phrase) for phrase in phrases):
            return topic
    if any(_contains(lowered, word) for word in _BARE_DEBT):
        return "debt"
    return None
