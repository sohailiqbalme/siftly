"""Deterministic scope guard (FR-13, M7-04).

Plain keyword matching, no model. A question asking for buy / sell /
hold advice, a price prediction, or personalised advice is out of scope
and is declined before any explanation is generated. No redirect target
is invented — the decline explains what the system can answer.

TODO(supervisor): confirm the decline wording and its Urdu translation
(handover decisions D33 and D36).
"""

import re

DECLINE_TEXT = (
    "I can't answer that. I can explain the figures and findings in "
    "this company's analysis, using only the verified evidence. I don't "
    "give buy, sell or hold advice, price predictions, or personal advice."
)

_ADVICE_PATTERNS = (
    r"should i buy",
    r"should i sell",
    r"should i hold",
    r"\bbuy\b",
    r"\bsell\b",
    r"\bhold\b",
    r"invest in",
    r"should i invest",
)

_PREDICTION_PATTERNS = (
    r"price prediction",
    r"target price",
    r"will the price",
    r"will it go up",
    r"will it go down",
    r"what will .* be worth",
    r"\bforecast\b",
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
    return None
