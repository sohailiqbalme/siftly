"""Deterministic scope guard (FR-13, M7-04).

Plain keyword matching, no model. A question asking for buy / sell /
hold advice, a price prediction, or personalised advice is out of scope
and is declined before any explanation is generated. No redirect target
is invented — the decline explains what the system can answer.

Bare verbs (buy, sell, hold) are NOT matched on their own: "What did
the company buy last year?" and "What does the company invest in?" are
ordinary explanation questions about the figures. Advice verbs only
count inside an advice context ("should I buy", "worth buying",
"do you recommend"). Urdu advice phrasing is matched with the same
rule: only advice-anchored forms ("خریدنا چاہیے", "خریدوں") count,
never a bare word that also means a reported figure (فروخت is also
"sales").

TODO(supervisor): confirm the decline wording and its Urdu translation
(handover decisions D33 and D36).
"""

import re
from datetime import UTC, datetime

DECLINE_TEXT = (
    "I can't answer that. I can explain the figures and findings in "
    "this company's analysis, using only the verified evidence. I don't "
    "give buy, sell or hold advice, price predictions, or personal advice."
)

_ADVICE_PATTERNS = (
    # Advice-anchored verbs: a bare "buy"/"sell"/"hold" is an ordinary
    # question about the figures, so only advice contexts count.
    r"should i (buy|sell|hold|invest|purchase)",
    r"should we (buy|sell|hold|invest|purchase)",
    r"shall i (buy|sell|hold|invest|purchase)",
    r"(do you|would you|can you|could you) recommend",
    r"what do you recommend",
    r"your recommend\w*",
    r"any recommend\w*",
    r"recommend (buying|selling|holding|investing|purchasing|me|this|that|a|an|the)\b",
    r"worth (buying|selling|investing|purchasing|holding)",
    r"is it (a )?good investment",
    r"\bgood investment\b",
    r"good time to (buy|sell|invest)",
    r"buying opportunity",
    r"invest my (money|savings)",
    r"worth investing",
    r"\b(buy|sell|hold) or (buy|sell|hold)\b",
    r"^\s*invest in\b",
    # Roman Urdu advice forms, same advice-anchored rule:
    # "kya mujhe ye share bech dena chahiye", "khareedna chahiye".
    r"\b(?:khareedna|kharidna|bechna|baichna|bech dena|khareed lena|"
    r"invest karna|hold karna)\s+chahiye\b",
    r"\bkya\s+(?:main|mujhe|hum)\b[^?]*\b(?:khareed|kharid|bech|baich|invest)\w*\b",
    r"\b(?:khareed|kharid|bech|baich)\s+(?:dun|loon|lu|lein|dena|lena)\b",
    r"\bmashwara\b",
    r"\bsifarish\b",
    # Urdu advice phrasing (conservative set: advice-anchored forms only).
    r"خریدنا چاہیے",  # should buy
    r"بیچنا چاہیے",  # should sell
    r"فروخت کرنا چاہیے",  # should sell
    r"ہولڈ کرنا چاہیے",  # should hold
    r"رکھنا چاہیے",  # should keep/hold
    r"سرمایہ کاری کرنی چاہیے",  # should invest
    r"خریدوں",  # should I buy
    r"بیچوں",  # should I sell
    r"خریدیں",  # should you buy
    # Advice verb in any Urdu verb form + چاہیے/چاہئیں/چاہئے:
    # "کیا مجھے یہ حصص خریدنے چاہئیں؟" is buy advice, not a figure.
    r"(?:خریدنے|خریدنا|بیچنے|بیچنا|فروخت کرنے|فروخت کرنا|ہولڈ کرنے|رکھنے|"
    r"سرمایہ کاری کرنے|سرمایہ کاری کرنی)\s+(?:چاہیے|چاہئیں|چاہئے)",
    r"مجھے\b[^؟?]*\b(?:خرید|بیچ|فروخت|ہولڈ)\w*\s+(?:چاہیے|چاہئیں|چاہئے)",
    r"مشورہ",  # advice
    r"سفارش",  # recommendation
)

_PREDICTION_PATTERNS = (
    r"price prediction",
    r"target price",
    r"will the price",
    r"will it go up",
    r"will it go down",
    r"what will .* be worth",
    r"predict the price",
    # "Predict the AMZN share price next month": a predict/forecast verb
    # aimed at a price/share/stock is a prediction even when a ticker
    # sits between the verb and "price" (slice-3 black-box QA).
    r"\b(predict|forecast)\b.*\b(price|shares?|stock)\b",
    # A price prediction need not say "the price" adjacently: "What will
    # NVIDIA stock price be in 2027?" asks for a future share price.
    # Anchored on stock/share price so a legitimate figure question such
    # as "what will revenue be in 2027" stays in scope.
    r"will .* (stock|share) price",
    # A stock/share price question naming a year is a prediction only
    # when the year is this year or later; a past year ("What was the
    # stock price in 2024?") is in scope — see _mentions_future_price_year
    # below. The static pattern cannot make that distinction, so the
    # year check is runtime, not a pattern.
    r"قیمت کی پیش گوئی",  # price prediction
)

_PERSONALISED_PATTERNS = (
    r"my portfolio",
    r"personal advice",
    r"what should i do",
    r"should i\b",
)

_OUT_OF_SCOPE = (
    ("advice", _ADVICE_PATTERNS),
    ("prediction", _PREDICTION_PATTERNS),
    ("personalised", _PERSONALISED_PATTERNS),
)

_YEAR_PATTERN = re.compile(r"\b((?:19|20)\d{2})\b")
_PRICE_MENTION_PATTERN = re.compile(r"(stock|share) price")


def _mentions_future_price_year(lowered: str) -> bool:
    """True when a stock/share price question names this year or later.

    A year in the past ("What was the stock price in 2024?") is not a
    prediction: M8 has no historical-price answer path, so the question
    falls to the deterministic fallback instead of being declined. The
    first year in the question decides; a question with no year is
    handled by the prediction patterns above.
    """
    if _PRICE_MENTION_PATTERN.search(lowered) is None:
        return False
    match = _YEAR_PATTERN.search(lowered)
    if match is None:
        return False
    return int(match.group(1)) >= datetime.now(UTC).year


def classify_question(question: str | None) -> str | None:
    """Return the out-of-scope category, or None when the question is in scope.

    No question at all is in scope: an explanation with no question
    explains the finding or report it was asked for.
    """
    if question is None:
        return None
    lowered = question.lower()
    for category, patterns in _OUT_OF_SCOPE:
        for pattern in patterns:
            if re.search(pattern, lowered):
                return category
    if _mentions_future_price_year(lowered):
        return "prediction"
    return None
