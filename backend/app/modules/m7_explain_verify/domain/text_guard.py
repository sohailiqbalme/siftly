"""Deterministic displayed-text guard for draft statements (FR-11, FR-13).

The claim verifier checks a statement's structured fields; this module
checks the words that will actually be shown. Three deterministic scans,
plain code only, never a model:

1. Numeric tokens: every standalone quantity in the text (ASCII or
   Urdu/Arabic-Indic digits, decimals, thousands separators, percents,
   signed values) is extracted so the verifier can require each one to
   be the verified value or evidence-linked. Dates, version strings,
   accession-style identifiers, and identifier tokens that contain a
   letter (``MET-005``, ``RULE-001``, ``10-K``) are references, not
   quantity claims, and are masked before scanning.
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

# Urdu/Arabic-Indic digits and separators -> ASCII, so a quantity written
# in Urdu digits is scanned (and compared) exactly like an ASCII one.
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

# Reference spans masked before the quantity scan: ISO dates, slash
# dates, version strings (1.0.0), accession numbers (0000320193-24-000123)
# and any token mixing letters with digits (MET-005, RULE-001, 10-K, X1).
_MASK_PATTERNS = (
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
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


def normalize_digits(text: str) -> str:
    """Return `text` with Urdu/Arabic-Indic digits mapped to ASCII."""
    return text.translate(_DIGIT_TRANSLATION)


def numeric_tokens(text: str) -> list[str]:
    """Return every standalone quantity token in `text`, normalized.

    Tokens are returned with thousands separators removed and Urdu
    digits mapped to ASCII, so ``١٢٫٥`` and ``12.5`` compare equal.
    Dates and identifier references are masked first (see module
    docstring); a percent sign stays part of the token, so ``12%``
    never silently equals a verified ``0.12`` ratio.
    """
    masked = normalize_digits(text)
    for pattern in _MASK_PATTERNS:
        masked = pattern.sub(" ", masked)
    return [token.replace(",", "") for token in _QUANTITY_PATTERN.findall(masked)]


def advice_or_prediction_in(text: str) -> bool:
    """True when displayed text carries advice, prediction or personal advice."""
    lowered = normalize_digits(text).lower()
    return any(pattern.search(lowered) for pattern in _ADVICE_RE)


def causal_claim_in(text: str) -> bool:
    """True when displayed text makes a causal claim with a connective."""
    lowered = normalize_digits(text).lower()
    return any(pattern.search(lowered) for pattern in _CAUSAL_RE)
