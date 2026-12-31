"""Deterministic displayed-text guard for draft statements (FR-11, FR-13).

The claim verifier checks a statement's structured fields; this module
checks the words that will actually be shown. Three deterministic scans,
plain code only, never a model:

1. Numeric tokens: every standalone quantity in the text (ASCII or
   Urdu/Arabic-Indic digits, decimals, thousands separators, percents,
   signed values) is extracted so the verifier can require each one to
   be the verified value or evidence-linked. Dates (ISO or plain
   "30 September 2025"), version strings, accession-style identifiers,
   and identifier tokens that contain a letter (``MET-005``,
   ``RULE-001``, ``10-K``) are references, not quantity claims, and are
   masked before scanning. Displayed-number spans keep the plain
   display affixes (``%``, ``×``, ``≈ $``, a currency code, scale
   words, ``8 of 9``) so
   the verifier can require each span to be a canonical plain form of
   an evidence value (see ``app.core.plain_format``).
2. Advice / prediction / personal-advice output guard: buy/sell/hold
   recommendations, price targets, future-price claims and
   personalised advice are blocked in the generated text itself
   (English, Urdu script, and common Roman Urdu), not only in the
   user's question (scope_guard covers the question side).
3. Causal-connective guard: a statement that is not a flagged causal
   hypothesis may not smuggle in a causal claim with "because",
   "due to", "led to" and their Urdu equivalents.

Residual limit, stated honestly: deterministic patterns cannot prove
the semantics of free text (for example a mislabelled figure or a
spelled-out number). The guards above plus the numeric-token scan are
the enforceable part; anything they block downgrades the whole answer
to the deterministic fallback.
"""

import re

from app.core.plain_format import normalize_digits, normalize_display_form
from app.modules.m7_explain_verify.domain.period_guard import mask_period_claims

__all__ = [
    "advice_or_prediction_in",
    "causal_claim_in",
    "internal_label_in",
    "displayed_number_spans",
    "normalize_digits",
    "numeric_tokens",
]

_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_URDU_MONTHS = "جنوری|فروری|مارچ|اپریل|مئی|جون|جولائی|اگست|ستمبر|اکتوبر|نومبر|دسمبر"

# Reference spans masked before the quantity scan: ISO dates, plain
# dates ("30 September 2025", "September 30, 2025", Urdu month names),
# slash dates, version strings (1.0.0), accession numbers
# (0000320193-24-000123) and any token mixing letters with digits
# (MET-005, RULE-001, 10-K, X1). A period label is a reference, not a
# quantity claim — but it is still a claim: period_guard checks every
# date/quarter/year in the text against the evidence period, so
# masking here never lets a wrong reporting year through unchecked.
_MASK_PATTERNS = (
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(rf"\b\d{{1,2}}\s+(?:{_MONTHS})\s+\d{{4}}\b", re.IGNORECASE),
    re.compile(rf"\b(?:{_MONTHS})\s+\d{{1,2}},\s*\d{{4}}\b", re.IGNORECASE),
    re.compile(rf"\b\d{{1,2}}\s+(?:{_URDU_MONTHS})\s+\d{{4}}\b"),
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"),
    re.compile(r"\b\d+(?:\.\d+){2,}\b"),
    re.compile(r"\b\d{6,}-\d{2}-\d{4,}\b"),
    re.compile(r"[A-Za-z_][A-Za-z0-9_]*-[A-Za-z0-9_-]*\d[A-Za-z0-9_-]*"),
    re.compile(r"\b\d+[A-Za-z][A-Za-z0-9_-]*\b"),
    re.compile(r"\b[A-Za-z]+[0-9][A-Za-z0-9]*\b"),
)

# One standalone quantity: optional sign/currency, grouped or plain
# digits with an optional decimal part (or a leading-dot decimal), an
# optional exponent and an optional percent sign.
_QUANTITY_PATTERN = re.compile(
    r"(?<![\w.])[-+]?[$€£]?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+|\.\d+|\d+)"
    r"(?:[eE][-+]?\d+)?%?(?![\w])"
)

_ADVICE_PATTERNS = (
    # English recommendations and personal advice.
    r"\byou should\b",
    r"\byou must (buy|sell|hold|invest)\b",
    r"\b(we|i) recommend\b",
    r"\brecommend(s|ed|ing)? (buying|selling|holding|investing|purchasing|that you)\b",
    r"\brecommendation (is )?to (buy|sell|hold|invest)\b",
    r"^\s*(buy|sell|hold)\b",
    r"\b(buy|sell|hold) (this|the|it|now|shares|stock|more)\b",
    r"\bgood (time to (buy|sell|invest)|investment)\b",
    r"\bworth (buying|selling|investing|holding)\b",
    r"\b(strong|weak) (buy|sell)\b",
    r"\bundervalued\b",
    r"\bovervalued\b",
    r"\byour (portfolio|savings|money|investment)\b",
    r"\bfor you personally\b",
    r"\bpersonal(ised|ized)? advice\b",
    # Price prediction.
    r"\bprice target\b",
    r"\btarget price\b",
    r"\bwill (rise|fall|reach|hit|climb|drop|increase|decrease|go up|go down|double)\b",
    r"\bexpected to (rise|fall|reach|hit|climb|drop|increase|decrease)\b",
    r"\bforecast\b",
    r"\bpredict(s|ed|ion|ing)?\b",
    r"\bupside potential\b",
    # Urdu script advice / prediction (advice-anchored forms only, so a
    # bare فروخت meaning "sales" in a figure explanation stays allowed).
    r"خریدنا چاہیے",
    r"بیچنا چاہیے",
    r"فروخت کرنا چاہیے",
    r"ہولڈ کرنا چاہیے",
    r"سرمایہ کاری کرنی چاہیے",
    r"آپ کو چاہیے",
    r"آپ کو خریدنا",
    r"مشورہ ہے کہ",
    r"سفارش (ہے|کرتے|کی جاتی)",
    r"ہدف قیمت",
    r"قیمت (بڑھے|گرے|پہنچے) گی",
    r"قیمت کی پیش گوئی",
    # Roman Urdu advice.
    r"\bkharidna chahiye\b",
    r"\bbechna chahiye\b",
    r"\baap ko chahiye\b",
)

_CAUSAL_PATTERNS = (
    r"\bbecause\b",
    r"\bdue to\b",
    r"\bcaused by\b",
    r"\bcauses?\b",
    r"\bled to\b",
    r"\bleads? to\b",
    r"\bdriven by\b",
    r"\bas a result of\b",
    r"\bowing to\b",
    r"\bthanks to\b",
    r"کی وجہ سے",
    r"کے باعث",
    r"کی بنا پر",
)

_ADVICE_RE = tuple(
    re.compile(pattern, re.IGNORECASE | re.MULTILINE) for pattern in _ADVICE_PATTERNS
)
_CAUSAL_RE = tuple(re.compile(pattern, re.IGNORECASE) for pattern in _CAUSAL_PATTERNS)


def _masked(text: str) -> str:
    """`text` with Urdu digits normalized and reference spans masked.

    Period claims (dates, month-years, quarters, years named as a
    period) are masked here and checked against the evidence period
    by period_guard instead — they are not quantities.
    """
    masked = mask_period_claims(normalize_digits(text))
    for pattern in _MASK_PATTERNS:
        masked = pattern.sub(" ", masked)
    return masked


def numeric_tokens(text: str) -> list[str]:
    """Return every standalone quantity token in `text`, normalized.

    Tokens are returned with thousands separators removed and Urdu
    digits mapped to ASCII, so ``١٢٫٥`` and ``12.5`` compare equal.
    Dates and identifier references are masked first (see module
    docstring); a percent sign stays part of the token, so ``12%``
    never silently equals a verified ``0.12`` ratio.
    """
    return [token.replace(",", "") for token in _QUANTITY_PATTERN.findall(_masked(text))]


# One displayed figure with its plain-form affixes: an optional ≈ mark,
# sign and currency symbol or code, the quantity, and an optional
# percent sign, ratio mark, scale word ("billion", "ارب") or score
# tail ("of 9"). The Urdu score form ("9 میں سے 8") is tried first so
# its leading 9 is not scanned as a figure of its own. Currency codes
# are listed so "PKR 19.3 billion" is one span (and must trace as that
# currency), while an ordinary capitalised word before a number is not
# swallowed into the figure.
_CURRENCY_CODES = (
    "USD|EUR|GBP|PKR|INR|AED|SAR|JPY|CNY|CHF|CAD|AUD|NZD|ZAR|BRL|MXN|KRW|"
    "TRY|RUB|PLN|SEK|NOK|DKK|SGD|HKD|QAR|KWD|OMR|BHD|EGP|MAD|NGN|KES|"
    "BDT|LKR|NPR|VND|THB|MYR|IDR|PHP|CLP|COP|PEN|ARS|UAH|CZK|HUF|RON|"
    "ILS|ISK|HRK|BGN|RSD|KZT|UZS|AZN|GEL|AMD|BYN|MNT|MMK|KHR|LAK|BND|"
    "TWD|FJD|PGK|MUR|TZS|UGX|GHS|ZMW|BWP|NAD|AOA|ETB|XOF|XAF|DZD|TND|"
    "LYD|SDG|IQD|JOD|LBP|YER|SYP|AFN|IRR|MVR|BTN|BOB|PYG|UYU|GTQ|HNL|"
    "NIO|CRC|PAB|DOP|JMD|TTD|BBD|BZD|GYD|SRD|AWG|XCD|BMD|KYD|BSD|HTG|"
    "CUP|VES|GEL|MDL|ALL|MKD|BAM|RSD|EUR"
)
_SPAN_PATTERN = re.compile(
    r"\b9\s+میں\s+سے\s+[-+]?\d+(?:\.\d+)?(?![\w])"
    r"|(?<![\w.])≈?\s*[-+]?(?:[$€£][-+]?|(?:" + _CURRENCY_CODES + r")\s+[-+]?)?"
    r"(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+|\.\d+|\d+)"
    r"(?:[eE][-+]?\d+)?"
    r"(?:%|×|\s+(?:thousand|million|billion|trillion|ہزار|ملین|ارب|کھرب)\b|\s+of\s+9\b)?"
    r"(?![\w])"
)


def displayed_number_spans(text: str) -> list[str]:
    """Return every displayed figure in `text`, affixes kept, normalized.

    ``Revenue grew +17.8% to ≈ $19.3 billion, a current ratio of 1.22×
    and a score of 8 of 9`` yields ``["+17.8%", "≈ $19.3 billion",
    "1.22×", "8 of 9"]``. Dates and identifiers are masked first, as
    in `numeric_tokens`. Spans are normalized with
    ``normalize_display_form`` so they compare directly against
    ``canonical_display_forms`` of an evidence value.
    """
    return [normalize_display_form(span) for span in _SPAN_PATTERN.findall(_masked(text))]


def advice_or_prediction_in(text: str) -> bool:
    """True when displayed text carries advice, prediction or personal advice."""
    lowered = normalize_digits(text).lower()
    return any(pattern.search(lowered) for pattern in _ADVICE_RE)


_INTERNAL_LABEL_RE = re.compile(
    r"\b(?:MET|RULE|VAL|FR|RM|AUD|OBS|DERIVED)-\d+(?:\.\d+)?\b"
    r"|\b(?:FYP|IIUI)\b|\bfinal[- ]year project\b|\bdecision D\d+\b"
    r"|\bTODO\b|\bprice_bars?\b",
    re.IGNORECASE,
)


def internal_label_in(text: str) -> bool:
    """True when displayed text carries an internal/project label.

    Metric/rule/requirement/audit codes and project/university labels
    belong in secured diagnostics, the API and academic records only —
    never in an assistant answer shown to a user. Tickers and filing
    accession numbers are not internal labels and stay allowed.
    """
    return bool(_INTERNAL_LABEL_RE.search(text))


def causal_claim_in(text: str) -> bool:
    """True when displayed text makes a causal claim with a connective."""
    lowered = normalize_digits(text).lower()
    return any(pattern.search(lowered) for pattern in _CAUSAL_RE)
