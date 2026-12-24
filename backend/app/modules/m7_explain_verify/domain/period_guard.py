"""Deterministic reporting-period guard for displayed text (FR-11).

The text guard masks dates as references before its quantity scan, so
a statement could carry the verified figure under the wrong reporting
period ("period ended 2023-09-30" for evidence ending 2024-09-28) and
pass. This module is the missing check: every period claim in the
displayed words — a full date (ISO, plain English, Urdu month names),
a month-year, a quarter, or a year named as a period ("in 2023",
"FY2023", "۲۰۲۳ میں") — must match an evidence
period the caller supplies. Urdu/Arabic-Indic digits are normalized
first, so ``۲۰۲۳`` is checked exactly like ``2023``.

Fail-closed by design: a claim that does not match blocks the
statement and the caller shows the deterministic fallback, so a
legitimate mention the guard cannot attribute (a prior-year
comparison, a filing date, a founding year) downgrades the answer
instead of risking a wrong period reaching the user. The caller only
invokes this when the evidence period is actually known; with no
known period there is nothing honest to check against.

Residual limits, stated honestly: spelled-out years ("twenty
twenty-three"), slash dates (day/month order is ambiguous), and
fiscal-quarter labels ("fiscal Q4", whose calendar quarter depends on
the company's fiscal year-end month, which Evidence does not carry)
are not quarter-checked — a fiscal claim's year still is.
"""

import re
from collections.abc import Callable, Collection
from datetime import date

from app.core.plain_format import normalize_digits

__all__ = ["duration_claim_failure", "mask_period_claims", "period_claim_failure"]

_MONTH_NAMES_EN = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)
_MONTH_NAMES_UR = (
    "جنوری",
    "فروری",
    "مارچ",
    "اپریل",
    "مئی",
    "جون",
    "جولائی",
    "اگست",
    "ستمبر",
    "اکتوبر",
    "نومبر",
    "دسمبر",
)
_MONTH_NUMBER: dict[str, int] = {
    **{name: index + 1 for index, name in enumerate(_MONTH_NAMES_EN)},
    **{name: index + 1 for index, name in enumerate(_MONTH_NAMES_UR)},
}
_MONTH_PATTERN = "|".join((*_MONTH_NAMES_EN, *_MONTH_NAMES_UR))
_YEAR = r"(?:19|20)\d{2}"

# Claim patterns, most specific first. Each match is consumed (masked)
# before the next scan so a full date's year is not re-read as a bare
# year claim, and a quarter's year is checked as part of the quarter.
_ISO_DATE_RE = re.compile(rf"\b({_YEAR})-(\d{{2}})-(\d{{2}})\b")
_PLAIN_DATE_RE = re.compile(rf"\b(\d{{1,2}})\s+({_MONTH_PATTERN})\s+({_YEAR})\b", re.IGNORECASE)
_MONTH_FIRST_DATE_RE = re.compile(
    rf"\b({_MONTH_PATTERN})\s+(\d{{1,2}}),?\s+({_YEAR})\b", re.IGNORECASE
)
_MONTH_YEAR_RE = re.compile(rf"\b({_MONTH_PATTERN})\s+({_YEAR})\b", re.IGNORECASE)
_YEAR_MONTH_RE = re.compile(rf"\b({_YEAR})-(\d{{2}})\b(?![-\d])")
_QUARTER_WORDS = {"first": 1, "second": 2, "third": 3, "fourth": 4}
_URDU_QUARTER_WORDS = {"پہلی": 1, "دوسری": 2, "تیسری": 3, "چوتھی": 4}
_QUARTER_RE = re.compile(
    rf"\b(?P<fiscal>fiscal\s+|fy\s*)?q(?P<quarter>[1-4])\b"
    rf"(?:\s*(?:of\s+)?(?P<fy>fy\s*)?(?P<year>{_YEAR})\b)?",
    re.IGNORECASE,
)
_YEAR_QUARTER_RE = re.compile(
    rf"\b(?P<fy>fy\s*)?(?P<year>{_YEAR})\s*(?P<fiscal>fiscal\s+)?q(?P<quarter>[1-4])\b",
    re.IGNORECASE,
)
_WORD_QUARTER_RE = re.compile(
    rf"\b(first|second|third|fourth)\s+quarter\s+of\s+({_YEAR})\b", re.IGNORECASE
)
_URDU_QUARTER_RE = re.compile(rf"(پہلی|دوسری|تیسری|چوتھی)\s+سہ\s+ماہی\s+({_YEAR})\b")
# A year named as a period, in period context only: a standalone
# four-digit figure that happens to look like a year ("the count is
# 2024") is a quantity for the text guard, not a period claim, so a
# bare year counts only with a period marker around it — English
# ("in/for/during/of/ended/year/fiscal/FY 2024", "2024 period",
# "(2024)", sentence-initial "2024 ...") or Urdu ("2024 میں",
# "سال 2024"). Each pattern captures the year in group "year".
_CONTEXT_YEAR_RES = (
    re.compile(
        rf"\b(?:in|for|during|of|ended|ending|year|fiscal(?:\s+year)?|fy)"
        rf"\s*(?:the\s+)?(?P<year>{_YEAR})\b(?!\.\d)",
        re.IGNORECASE,
    ),
    re.compile(rf"\b(?P<year>{_YEAR})\s+(?:period|fiscal|year)\b", re.IGNORECASE),
    re.compile(rf"\(\s*(?P<year>{_YEAR})\s*\)"),
    re.compile(rf"(?:^|[.!؟]\s+)(?P<year>{_YEAR})\b(?!\.\d)"),
    re.compile(rf"(?<![\w.-])(?P<year>{_YEAR})\s+(?:میں|برائے|کا|کی|کے)\b"),
    re.compile(rf"(?:سال|برائے)\s+(?P<year>{_YEAR})\b"),
)

# Every period-claim pattern, most specific first, for masking claims
# out of the quantity scan (see mask_period_claims).
_CLAIM_PATTERNS = (
    _ISO_DATE_RE,
    _PLAIN_DATE_RE,
    _MONTH_FIRST_DATE_RE,
    _MONTH_YEAR_RE,
    _YEAR_MONTH_RE,
    _YEAR_QUARTER_RE,
    _QUARTER_RE,
    _WORD_QUARTER_RE,
    _URDU_QUARTER_RE,
    *_CONTEXT_YEAR_RES,
)


_QUARTERLY_CLAIMS = (
    "quarterly",
    "three months",
    "3 months",
    "quarter ended",
    "quarter ending",
    "سہ ماہی",
)
_ANNUAL_CLAIMS = (
    "annual",
    "full year",
    "full-year",
    "year ended",
    "year ending",
    "twelve months",
    "12 months",
    "fiscal year",
    "سالانہ",
)


def duration_claim_failure(text: str, allowed_types: Collection[str]) -> str | None:
    """Failure when text claims a duration the evidence does not have.

    ``allowed_types`` holds statement period types (``annual`` /
    ``quarterly``). A quarterly claim ("three months ended ...") against
    annual evidence, or an annual claim against quarterly evidence,
    blocks exactly like a wrong period-end date. No known type means
    the claim stays unjudged, never guessed.
    """
    allowed = {item for item in allowed_types if item in ("annual", "quarterly")}
    if not allowed:
        return None
    lowered = normalize_digits(text).lower()
    claimed: set[str] = set()
    if any(phrase in lowered for phrase in _QUARTERLY_CLAIMS):
        claimed.add("quarterly")
    if any(phrase in lowered for phrase in _ANNUAL_CLAIMS):
        claimed.add("annual")
    wrong = claimed - allowed
    if wrong:
        return (
            f"statement text claims a {sorted(wrong)[0]} duration that does not "
            f"match the evidence period type ({', '.join(sorted(allowed))})"
        )
    return None


def mask_period_claims(text: str) -> str:
    """`text` (digits already normalized) with period claims blanked.

    Period claims are references for the quantity scan — the same
    rule full dates have always had — because this module checks
    them against the evidence period separately. Without masking, a
    correct "in 2024" would read as an unverified figure and block,
    and a wrong one would block for the wrong reason.
    """
    masked = text
    for pattern in _CLAIM_PATTERNS:
        masked = pattern.sub(" ", masked)
    return masked


def _calendar_quarter(day: date) -> int:
    return (day.month - 1) // 3 + 1


def _failure(claim: str, allowed: Collection[date]) -> str:
    periods = ", ".join(sorted(period.isoformat() for period in allowed))
    return (
        f"statement text claims a period ({claim}) that does not match "
        f"the evidence period ({periods})"
    )


def period_claim_failure(text: str, allowed_periods: Collection[date]) -> str | None:
    """Failure reason when `text` claims a period outside `allowed_periods`.

    `allowed_periods` are the evidence period-end dates the statement
    may name. A full date must equal one exactly; a month-year must
    match one's month and year; a quarter must be the calendar
    quarter containing one (a fiscal quarter's year must still match,
    its quarter number is not checked — see module docstring); a year
    named as a period must be one's year. Returns None when every
    claim matches or the text makes no period claim.
    """
    allowed = frozenset(allowed_periods)
    if not allowed:
        return None
    remaining = normalize_digits(text)

    def consume(
        pattern: re.Pattern[str], check: Callable[[re.Match[str]], str | None]
    ) -> str | None:
        nonlocal remaining
        failure: str | None = None

        def replace(match: re.Match[str]) -> str:
            nonlocal failure
            if failure is None:
                failure = check(match)
            return " "

        remaining = pattern.sub(replace, remaining)
        return failure

    def check_full_date(year: int, month: int, day: int, claim: str) -> str | None:
        try:
            claimed = date(year, month, day)
        except ValueError:
            return _failure(claim, allowed)
        return None if claimed in allowed else _failure(claim, allowed)

    failure = consume(
        _ISO_DATE_RE,
        lambda m: check_full_date(int(m[1]), int(m[2]), int(m[3]), m[0]),
    )
    if failure is not None:
        return failure
    failure = consume(
        _PLAIN_DATE_RE,
        lambda m: check_full_date(int(m[3]), _MONTH_NUMBER[m[2].lower()], int(m[1]), m[0]),
    )
    if failure is not None:
        return failure
    failure = consume(
        _MONTH_FIRST_DATE_RE,
        lambda m: check_full_date(int(m[3]), _MONTH_NUMBER[m[1].lower()], int(m[2]), m[0]),
    )
    if failure is not None:
        return failure

    def check_month_year(year: int, month: int, claim: str) -> str | None:
        if any(period.year == year and period.month == month for period in allowed):
            return None
        return _failure(claim, allowed)

    failure = consume(
        _MONTH_YEAR_RE,
        lambda m: check_month_year(int(m[2]), _MONTH_NUMBER[m[1].lower()], m[0]),
    )
    if failure is not None:
        return failure
    failure = consume(
        _YEAR_MONTH_RE,
        lambda m: check_month_year(int(m[1]), int(m[2]), m[0]),
    )
    if failure is not None:
        return failure

    def check_quarter(quarter: int, year: int | None, fiscal: bool, claim: str) -> str | None:
        for period in allowed:
            if year is not None and period.year != year:
                continue
            if fiscal or _calendar_quarter(period) == quarter:
                return None
        return _failure(claim, allowed)

    failure = consume(
        _YEAR_QUARTER_RE,
        lambda m: check_quarter(
            int(m["quarter"]),
            int(m["year"]),
            bool(m["fiscal"] or m["fy"]),
            m[0],
        ),
    )
    if failure is not None:
        return failure
    failure = consume(
        _QUARTER_RE,
        lambda m: check_quarter(
            int(m["quarter"]),
            int(m["year"]) if m["year"] else None,
            bool(m["fiscal"] or m["fy"]),
            m[0],
        ),
    )
    if failure is not None:
        return failure
    failure = consume(
        _WORD_QUARTER_RE,
        lambda m: check_quarter(_QUARTER_WORDS[m[1].lower()], int(m[2]), False, m[0]),
    )
    if failure is not None:
        return failure
    failure = consume(
        _URDU_QUARTER_RE,
        lambda m: check_quarter(_URDU_QUARTER_WORDS[m[1]], int(m[2]), False, m[0]),
    )
    if failure is not None:
        return failure

    def check_context_year(match: re.Match[str]) -> str | None:
        year = int(match["year"])
        if any(period.year == year for period in allowed):
            return None
        return _failure(match[0], allowed)

    for pattern in _CONTEXT_YEAR_RES:
        failure = consume(pattern, check_context_year)
        if failure is not None:
            return failure
    return None
