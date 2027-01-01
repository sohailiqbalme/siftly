"""Plain display formatting for verified figures (non-expert readability).

One job: turn an exact, already-verified Decimal into the short form a
student reads — ``67.8%``, ``+17.8%``, ``≈ $19.3 billion``, ``1.22×``,
``8 of 9``. Formatting is deterministic (Decimal, ROUND_HALF_UP, fixed
decimal places per form) and display-only: Evidence records keep the
exact full value unchanged, and the claim verifier accepts a displayed
figure only when it is exactly one of these canonical forms of the
evidence value (see ``canonical_display_forms``), so a rounded display
can never smuggle in a different figure.

Decimal places are fixed per form (percent 1, ratio/plain 2, compact
currency 1) with one exception: a non-zero value that would round to
zero at the fixed places gains places (up to 4) until it shows, so a
tiny real figure never displays as ``0.0%``.
"""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.core.decimal_precision import ROUNDING_MODE

# Urdu/Arabic-Indic digits and separators -> ASCII, so a quantity written
# in Urdu digits compares exactly like an ASCII one. Owned here because
# both the formatter's canonical forms and the M7 text guard need it.
_DIGIT_TRANSLATION = str.maketrans(
    {
        **{chr(0x660 + offset): str(offset) for offset in range(10)},  # ٠-٩
        **{chr(0x6F0 + offset): str(offset) for offset in range(10)},  # ۰-۹
        "٫": ".",  # Arabic decimal separator
        "٬": ",",  # Arabic thousands separator
        "−": "-",  # unicode minus
        "٪": "%",  # Arabic percent sign
    }
)

_MAX_PLACES = 4
_CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£"}
# (divisor, English scale word, Urdu scale word), largest first.
_SCALES: tuple[tuple[Decimal, str, str], ...] = (
    (Decimal(10) ** 12, "trillion", "کھرب"),
    (Decimal(10) ** 9, "billion", "ارب"),
    (Decimal(10) ** 6, "million", "ملین"),
    (Decimal(10) ** 3, "thousand", "ہزار"),
)
# Growth metrics read as signed change; every other ratio is a level.
_SIGNED_PERCENT_METRICS = frozenset({"MET-001", "MET-002"})
_SCORE_OUT_OF = {"MET-024": 9}
# Compact money at or above this magnitude is rounded for reading and
# carries the ≈ mark, matching web/mobile; below it the amount is
# shown grouped with cents only when the exact value has them.
_APPROX_THRESHOLD = Decimal(10_000)


@dataclass(frozen=True)
class DisplayContext:
    """What one evidence figure is: metric, unit and currency context.

    The verifier traces a displayed figure only in the form family this
    context allows (a ratio as a percent, an ``x`` unit as a multiple, a
    currency unit as money in that currency, the Piotroski points as a
    score). An empty context allows only the exact/plain form — a
    percent, multiple, score or currency symbol is never invented for a
    bare value. ``currency`` is the statement currency when known; for a
    currency unit it wins over the unit code, matching the assistant
    fact pack's display value.
    """

    metric_id: str = ""
    unit: str = ""
    currency: str = ""
    metric_name: str = ""
    period_type: str = ""
    issuer: str = ""


def normalize_digits(text: str) -> str:
    """Return `text` with Urdu/Arabic-Indic digits mapped to ASCII."""
    return text.translate(_DIGIT_TRANSLATION)


def _rounded(value: Decimal, places: int) -> Decimal:
    """Round half-up to `places` decimals, gaining places while non-zero hides."""
    while True:
        quantum = Decimal(1).scaleb(-places)
        result = value.quantize(quantum, rounding=ROUNDING_MODE)
        if result != 0 or value == 0 or places >= _MAX_PLACES:
            return result
        places += 1


def _grouped(value: Decimal) -> str:
    """Format a Decimal with thousands separators, keeping its decimals."""
    return f"{value:,f}"


def format_percent(value: Decimal, *, signed: bool = False) -> str:
    """A ratio as a percent: 0.678 -> ``67.8%``; signed growth -> ``+17.8%``.

    A value that rounds to zero shows ``0.0%`` with no sign, signed or
    not — ``+0.0%`` would claim a direction the figure does not have.
    """
    percent = _rounded(value * 100, 1)
    if percent == 0:
        percent = abs(percent)
    sign = "+" if signed and percent > 0 else ""
    return f"{sign}{_grouped(percent)}%"


def format_ratio(value: Decimal) -> str:
    """A multiple as ``1.22×`` (two decimals, more only for tiny values)."""
    ratio = _rounded(value, 2)
    if ratio == 0:
        ratio = abs(ratio)
    return f"{_grouped(ratio)}×"


def format_plain_number(value: Decimal) -> str:
    """A plain number: whole values grouped, others two decimals.

    Used where no unit form applies (Altman Z-Score, a recorded finding
    value): 8 -> ``8``, 2.8512 -> ``2.85``, 1234567 -> ``1,234,567``.
    """
    if value == value.to_integral_value() and abs(value) < Decimal(10) ** 15:
        return _grouped(value.quantize(Decimal(1), rounding=ROUNDING_MODE))
    number = _rounded(value, 2)
    if number == 0:
        number = abs(number)
    return _grouped(number)


def format_currency(value: Decimal, currency: str = "USD", language: str = "en") -> str:
    """Money in compact plain form: ``≈ $19.3 billion``, ``≈ -$1.2 million``.

    Amounts of 10,000 or more use a scale word with one decimal
    (promoting to the next scale when rounding reaches 1000.0 of the
    smaller one) and carry the ≈ mark, as on web/mobile, so rounding
    for reading is never silent. Smaller amounts show the exact
    grouped figure (``$1,000``, never ``$1.0 thousand`` beside a raw
    ``$180`` in the next answer), with cents only when the exact
    value has them. A currency with no symbol here keeps its code
    (``≈ PKR 19.3 billion``) — never a guessed symbol.
    """
    symbol = _CURRENCY_SYMBOLS.get(currency.upper())
    prefix = symbol if symbol is not None else f"{currency.upper()} "
    sign = "-" if value < 0 else ""
    magnitude = abs(value)
    if magnitude >= _APPROX_THRESHOLD:
        for index, (divisor, english, urdu) in enumerate(_SCALES):
            if magnitude >= divisor:
                scaled = _rounded(magnitude / divisor, 1)
                if scaled >= 1000 and index > 0:
                    divisor, english, urdu = _SCALES[index - 1]
                    scaled = _rounded(magnitude / divisor, 1)
                word = urdu if language == "ur" else english
                approx = "≈ " if magnitude >= _APPROX_THRESHOLD else ""
                return f"{approx}{sign}{prefix}{_grouped(scaled)} {word}"
    if magnitude == magnitude.to_integral_value():
        return f"{sign}{prefix}{_grouped(magnitude.quantize(Decimal(1), rounding=ROUNDING_MODE))}"
    cents = _rounded(magnitude, 2)
    return f"{sign}{prefix}{_grouped(cents)}"


def format_score(value: Decimal, out_of: int = 9, language: str = "en") -> str:
    """A points score as ``8 of 9`` (Urdu: ``9 میں سے 8``)."""
    points = format_plain_number(value)
    if language == "ur":
        return f"{out_of} میں سے {points}"
    return f"{points} of {out_of}"


def format_metric_value(metric_id: str, unit: str, value: Decimal, language: str = "en") -> str:
    """Format one metric value by its registry unit (ratio/x/currency/points).

    The unit comes from the metric definition, never guessed from the
    value's size: a ratio is always a percent, an ``x`` unit always a
    multiple, a currency code always money, points a score or plain
    number. An unknown unit falls back to a plain number.
    """
    if metric_id in _SCORE_OUT_OF:
        return format_score(value, _SCORE_OUT_OF[metric_id], language)
    if unit == "ratio":
        return format_percent(value, signed=metric_id in _SIGNED_PERCENT_METRICS)
    if unit == "x":
        return format_ratio(value)
    if unit == "points":
        return format_plain_number(value)
    if len(unit) == 3 and unit.isalpha():
        return format_currency(value, unit, language)
    return format_plain_number(value)


def normalize_display_form(text: str) -> str:
    """Normalize a displayed figure for comparison with a canonical form.

    Urdu digits become ASCII, thousands separators and repeated spaces
    are removed, so ``$19.3 billion`` and ``$19.3  billion`` compare
    equal while ``$19.4 billion`` never does.
    """
    normalized = normalize_digits(text).replace(",", "").replace("≈", "≈ ")
    return " ".join(normalized.split())


def _currency_forms(value: Decimal, currency: str) -> set[str]:
    """Money forms for exactly this currency, English and Urdu scales.

    The symbol form (``≈ $19.3 billion``) and the code form
    (``≈ USD 19.3 billion``) both trace; a different currency's symbol
    or code never does, and the bare scaled amount (``19.3 billion``)
    never traces — the currency is part of the claim.
    """
    code = currency.upper()
    forms: set[str] = set()
    for language in ("en", "ur"):
        form = format_currency(value, code, language)
        forms.add(form)
        symbol = _CURRENCY_SYMBOLS.get(code)
        if symbol is not None and symbol in form:
            forms.add(form.replace(symbol, f"{code} ", 1))
    return forms


def canonical_display_forms(
    value: Decimal, context: DisplayContext | None = None
) -> frozenset[str]:
    """Plain display forms this value may appear as, given its context.

    The verifier's contract: a displayed figure traces to an evidence
    value only when it is one of these forms (or the exact value
    itself). The context decides the family — a margin (ratio) traces
    as a percent, never as ``0.12×`` or ``$0.12``; a Piotroski score
    (points) traces as ``8 of 9``, never as ``800.0%``; cash flow
    traces as money in its own currency only, never in another
    currency or bare. Growth percents keep their sign; other percents
    carry no invented ``+``. With no unit/metric context only the
    plain form traces, so an invented percent or currency symbol on a
    bare value blocks. A form that is not generated here — ``12%``
    for 0.12, ``≈ $19.4 billion`` for 19.3 billion — does not trace.
    """
    chosen = context if context is not None else DisplayContext()
    unit = chosen.unit.strip()
    forms = {format_plain_number(value)}
    if unit == "ratio":
        forms.add(format_percent(value, signed=chosen.metric_id in _SIGNED_PERCENT_METRICS))
    elif unit == "x":
        forms.add(format_ratio(value))
    elif unit == "points":
        if chosen.metric_id in _SCORE_OUT_OF:
            forms.add(format_score(value, _SCORE_OUT_OF[chosen.metric_id], "en"))
            forms.add(format_score(value, _SCORE_OUT_OF[chosen.metric_id], "ur"))
    elif len(unit) == 3 and unit.isalpha():
        forms.update(_currency_forms(value, chosen.currency.strip() or unit))
    elif not unit and chosen.metric_id in _SCORE_OUT_OF:
        forms.add(format_score(value, _SCORE_OUT_OF[chosen.metric_id], "en"))
        forms.add(format_score(value, _SCORE_OUT_OF[chosen.metric_id], "ur"))
    elif not unit and chosen.metric_id in _SIGNED_PERCENT_METRICS:
        forms.add(format_percent(value, signed=True))
    return frozenset(normalize_display_form(form) for form in forms)


_MONTHS_EN = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_MONTHS_UR = (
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
_CODE_PATTERN = re.compile(r"\s*\((?:MET|RULE)-\d+\)|(?:MET|RULE)-\d+\s*")


def plain_date(day: date, language: str = "en") -> str:
    """A period-end date in plain words: ``30 September 2025``."""
    months = _MONTHS_UR if language == "ur" else _MONTHS_EN
    return f"{day.day} {months[day.month - 1]} {day.year}"


def plain_name(name: str) -> str:
    """A display name with any metric/rule code stripped out."""
    cleaned = _CODE_PATTERN.sub("", name).strip(" -")
    return cleaned or "figure"
