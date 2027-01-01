"""False-premise detection for assistant questions (FR-12).

One job: decide, deterministically, whether a question states a
premise that the verified evidence contradicts — a claimed figure
("net margin rose to 45%"), a comparator ("current ratio was below
0.5"), a direction ("revenue fell"), a sign ("P/E was negative",
"made a net loss", "paid no dividend") — so the answer can correct
the premise explicitly before giving the cited correct figure, or
abstain with the correction when no figure exists.

The claimed figure itself is never repeated in the answer: the
correction is a plain statement with no number, so nothing
unsupported can enter the verified text. Detection is conservative:
dates, years and metric/rule codes are stripped before any number is
read as a claim, a claim that agrees with the evidence (within
display rounding) is not corrected, and a bare question with no
assertion is never corrected. Numeric and comparator claims are
attributed only when the answer covers exactly one figure, so a
number in a multi-figure question is never pinned on the wrong one.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from app.contracts.metrics import MetricResult

# Dates and codes are references, not claims about a figure.
_STRIP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b(?:met|rule)-\d+\b"),
    re.compile(r"\b(?:fy|fiscal(?:\s+year)?)\s*(?:19|20)\d{2}\b"),
    re.compile(r"\b(?:19|20)\d{2}\b"),
    re.compile(
        r"\b\d{1,2}\s+(?:january|february|march|april|may|june|july|august|"
        r"september|october|november|december)\s+\d{4}\b"
    ),
)

_SCALE_WORDS: dict[str, Decimal] = {
    "thousand": Decimal(10) ** 3,
    "million": Decimal(10) ** 6,
    "billion": Decimal(10) ** 9,
    "trillion": Decimal(10) ** 12,
}

_NUMBER = r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[+-]?\d+(?:\.\d+)?"
_PERCENT_CLAIM = re.compile(r"(" + _NUMBER + r")\s*(?:%|percent\b|per\s*cent\b)")
_MONEY_CLAIM = re.compile(
    r"([+-]?)\s*[$€£]\s*(" + _NUMBER + r")\s*(thousand|million|billion|trillion)?\b"
    r"|([+-]?)\s*(" + _NUMBER + r")\s*(thousand|million|billion|trillion)\s+"
    r"(?:dollars|usd|euros|pounds)\b"
)
_MULTIPLE_CLAIM = re.compile(r"(" + _NUMBER + r")\s*(?:×|x\b)")
_COMPARATOR_CLAIM = re.compile(
    r"\b(below|under|less than|lower than|above|over|more than|higher than|"
    r"at least|at most|no more than|no less than)\s+"
    r"([+-]?)\s*[$€£]?\s*(" + _NUMBER + r")\s*(%|percent|×|x\b|"
    r"thousand|million|billion|trillion)?"
)
_EQUALITY_CLAIM = re.compile(
    r"\b(?:was|is|were|are|equals?|equal to|rose to|fell to|grew to|dropped to|"
    r"only|about|around|approximately|approx\.?|nearly|of)\s+"
    r"([+-]?)\s*[$€£]?\s*(" + _NUMBER + r")\s*(%|percent|×|x\b|"
    r"thousand|million|billion|trillion)?"
)

_NEGATIVE_DIRECTION = (
    "fell",
    "falling",
    "declined",
    "declining",
    "dropped",
    "decreased",
    "shrank",
    "contracted",
    "negative growth",
)
_POSITIVE_DIRECTION = (
    "rose",
    "rising",
    "grew",
    "growing",
    "increased",
    "climbed",
    "positive growth",
)
# Assertion phrases that claim a figure exists or has a sign, used when
# the figure is in fact not available: the premise is corrected and
# the answer abstains.
_UNAVAILABLE_ASSERTIONS = (
    "safe zone",
    "distress zone",
    "grey zone",
    "gray zone",
    "no dividend",
    "paid no",
    "net loss",
    "made a loss",
    "was zero",
    "is zero",
    "must be zero",
    "reported gross profit",
)


def _clean(question: str) -> str:
    """Lowercase the question and strip dates, years and codes."""
    text = question.lower()
    for pattern in _STRIP_PATTERNS:
        text = pattern.sub(" ", text)
    # Per-unit denominators ("out of every 100 rupees", "per 100") are
    # the framing of a margin question, not a claimed figure.
    text = re.sub(
        r"\b(?:out of|per|every|each)\s+(?:100|one|1)\b"
        r"(?:\s+(?:rupees|dollars|rs))?",
        " ",
        text,
    )
    return text


def _sign_asserted(text: str, sign: str) -> bool:
    """True when `sign` is asserted, not asked as an alternative.

    "Was operations cash positive or negative?" and "did it bring
    cash in or push it out?" ask which sign; they assert neither.
    "P/E was negative, right?" asserts the sign.
    """
    if sign not in text:
        return False
    other = "negative" if sign == "positive" else "positive"
    if other in text:
        return False
    return bool(
        re.search(
            r"\b(?:was|is|were|are|remained|stayed|generated|produced|"
            r"reported|turned)\b[^?]*\b" + sign + r"\b",
            text,
        )
        or re.search(r"\b" + sign + r"\s+(?:operating\s+)?cash\s+flow\b", text)
    )


def _decimal(text: str) -> Decimal | None:
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None


def _claim_value(number: Decimal, tail: str | None, unit: str) -> Decimal | None:
    """A claimed number converted into the metric's unit family.

    A percent claim converts to a ratio only for a ratio metric; a
    scale word multiplies a money claim; a multiple claim fits an
    ``x`` metric. A claim from a different family than the metric is
    not attributed to it (returns None) rather than guessed at.
    """
    tail = (tail or "").strip()
    if tail in ("%", "percent", "per cent"):
        return number / 100 if unit == "ratio" else None
    if tail in _SCALE_WORDS:
        return number * _SCALE_WORDS[tail] if len(unit) == 3 and unit.isalpha() else None
    if tail in ("×", "x"):
        return number if unit == "x" else None
    return number


def _agrees(claim: Decimal, value: Decimal, unit: str) -> bool:
    """True when a claimed figure agrees within display rounding."""
    if unit == "points":
        return claim == value
    absolute = Decimal("0.005") if unit == "ratio" else Decimal("0.01")
    return abs(claim - value) <= max(absolute, abs(value) * Decimal("0.01"))


def _numeric_claims(text: str, unit: str) -> list[Decimal]:
    """Claimed figures in the question, in the metric's unit family."""
    claims: list[Decimal] = []
    for match in _PERCENT_CLAIM.finditer(text):
        number = _decimal(match.group(1))
        if number is not None:
            converted = _claim_value(number, "%", unit)
            if converted is not None:
                claims.append(converted)
    for match in _MONEY_CLAIM.finditer(text):
        sign = match.group(1) or match.group(4) or ""
        number = _decimal(match.group(2) or match.group(5) or "")
        scale = match.group(3) or match.group(6)
        if number is None:
            continue
        if sign == "-" and number > 0:
            number = -number
        converted = _claim_value(number, scale, unit)
        if converted is not None and len(unit) == 3 and unit.isalpha():
            claims.append(converted)
    for match in _MULTIPLE_CLAIM.finditer(text):
        number = _decimal(match.group(1))
        if number is not None:
            converted = _claim_value(number, "×", unit)
            if converted is not None:
                claims.append(converted)
    if not claims:
        # A bare number counts as a claim only in an equality context
        # ("was 0.5", "only 20"), never on its own.
        for match in _EQUALITY_CLAIM.finditer(text):
            number = _decimal(match.group(2))
            if number is None:
                continue
            if match.group(1) == "-" and number > 0:
                number = -number
            converted = _claim_value(number, match.group(3), unit)
            if converted is not None:
                claims.append(converted)
    return claims


def _comparator_contradicted(text: str, value: Decimal, unit: str) -> bool:
    """True when a below/above claim about the figure is false."""
    for match in _COMPARATOR_CLAIM.finditer(text):
        word, sign, raw, tail = match.groups()
        number = _decimal(raw)
        if number is None:
            continue
        if sign == "-" and number > 0:
            number = -number
        claim = _claim_value(number, tail, unit)
        if claim is None:
            continue
        epsilon = Decimal("0.000000001")
        if word in ("below", "under", "less than", "lower than") and value >= claim - epsilon:
            return True
        if word in ("above", "over", "more than", "higher than") and value <= claim + epsilon:
            return True
        if word in ("at least", "no less than") and value < claim - epsilon:
            return True
        if word in ("at most", "no more than") and value > claim + epsilon:
            return True
    return False


def _direction_contradicted(text: str, result: MetricResult, value: Decimal) -> bool:
    """True when a direction/sign assertion contradicts the figure."""
    metric_id = result.metric_id
    if metric_id in ("MET-001", "MET-002"):
        if value > 0 and any(word in text for word in _NEGATIVE_DIRECTION):
            return True
        if value < 0 and any(word in text for word in _POSITIVE_DIRECTION):
            return True
    if (
        _sign_asserted(text, "negative")
        and value > 0
        and metric_id
        not in (
            "MET-001",
            "MET-002",
        )
    ):
        # "P/E was negative" and the like; growth metrics are handled
        # by the direction words above ("negative growth").
        return True
    if _sign_asserted(text, "positive") and value < 0:
        return True
    if value > 0 and ("net loss" in text or "made a loss" in text):
        # A positive net margin, P/E or net-income growth cannot sit
        # on a net loss.
        if metric_id in ("MET-002", "MET-005", "MET-020"):
            return True
    if metric_id == "MET-023" and value > 0:
        if "no dividend" in text or "paid no" in text or "was zero" in text or "is zero" in text:
            return True
    if metric_id == "MET-013" and value >= 1:
        if "could not cover" in text or "cannot cover" in text or "can't cover" in text:
            return True
    if value != 0 and ("was zero" in text or "is zero" in text or "must be zero" in text):
        return True
    return False


def _unavailable_premise(text: str, unit: str) -> bool:
    """True when the question asserts a figure that is not available."""
    if _numeric_claims(text, unit):
        return True
    if _COMPARATOR_CLAIM.search(text):
        return True
    return any(phrase in text for phrase in _UNAVAILABLE_ASSERTIONS)


def premise_contradicted(question: str, results: list[MetricResult]) -> bool:
    """True when the question's premise contradicts the verified results.

    Computed figures are checked against claimed figures, comparators
    and direction/sign assertions; an unavailable figure is checked
    for an assertion that it exists. Numeric attribution needs
    exactly one result; direction assertions are tied to their metric
    and apply per result.
    """
    if not results:
        return False
    text = _clean(question)
    for result in results:
        if result.status != "computed" or result.value is None:
            if len(results) == 1 and _unavailable_premise(text, result.unit):
                return True
            continue
        value = result.value
        if _direction_contradicted(text, result, value):
            return True
        if len(results) == 1:
            if _comparator_contradicted(text, value, result.unit):
                return True
            for claim in _numeric_claims(text, result.unit):
                if not _agrees(claim, value, result.unit):
                    return True
    return False


def line_item_premise_contradicted(question: str, value: Decimal | None) -> bool:
    """True when a premise about one reported line item is contradicted.

    ``value`` is the verified reported figure, or None when the line
    was not reported (the answer then abstains with the correction).
    Money claims are compared in raw currency units; the sign and
    direction assertions apply as for metrics.
    """
    text = _clean(question)
    if value is None:
        return _unavailable_premise(text, "USD") or bool(_EQUALITY_CLAIM.search(text))
    if _sign_asserted(text, "negative") and value > 0:
        return True
    if _sign_asserted(text, "positive") and value < 0:
        return True
    if value > 0 and ("net loss" in text or "made a loss" in text):
        return True
    if _comparator_contradicted(text, value, "USD"):
        return True
    for claim in _numeric_claims(text, "USD"):
        if not _agrees(claim, value, "USD"):
            return True
    return False
