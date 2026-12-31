"""Deterministic non-stock query guard for the M8 assistant (FR-12, FR-13).

One job: detect greetings, platform/system help questions, personal
questions, and obvious off-topic queries that do not belong to the
company's verified financial analysis. Stock and metric queries stay
completely untouched so the LLM or deterministic draft path handles
them normally.
"""

from __future__ import annotations

import re
from typing import Literal

NonStockCategory = Literal["greeting", "system", "personal", "off_topic"]

_FINANCIAL_CONTEXT_WORDS: tuple[str, ...] = (
    "stock",
    "share",
    "company",
    "business",
    "profit",
    "profitable",
    "profitability",
    "margin",
    "revenue",
    "sales",
    "income",
    "cash",
    "debt",
    "asset",
    "equity",
    "risk",
    "finding",
    "peer",
    "compare",
    "growth",
    "ratio",
    "score",
    "filing",
    "report",
    "financial",
    "balance",
    "earnings",
    "dividend",
    "valuation",
    "منافع",
    "آمدنی",
    "قرض",
    "نقد",
    "خطرہ",
    "موازنہ",
    "کمپنی",
    "اسٹاک",
    # Roman Urdu financial words: profit, debt, cash, risk, shares.
    "munafa",
    "qarz",
    "naqdi",
    "khatra",
    "hissay",
    "hisse",
)

_GREETING_ONLY = re.compile(
    r"^(?:hi+|hello+|hey+|hii+|helo|good\s+(?:morning|afternoon|evening)|"
    r"assalam(?:\s*o?\s*alaikum)?|salam|thanks|thank\s+you|ok|okay|bye|goodbye|"
    r"how\s+are\s+you|how\s+r\s+u|what'?s\s+up|"
    # Roman Urdu greetings: "aap kaise hain" (how are you), "shukriya".
    r"aap\s+kaise\s+hain|kaise\s+ho|shukriya|"
    r"سلام|السلام\s+علیکم|شکریہ|آپ\s+کیسے\s+ہیں)[\s!.,?؟]*$",
    re.IGNORECASE,
)

_SYSTEM_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bwho\s+are\s+you\b",
        r"\bwhat\s+are\s+you\b",
        r"\bwhat\s+can\s+you\s+do\b",
        r"\bwhat\s+do\s+you\s+do\b",
        r"\bhow\s+do\s+you\s+work\b",
        r"\bhow\s+does\s+(?:this|the)\s+(?:system|app|platform|assistant|site)\s+work\b",
        r"\bwhat\s+is\s+(?:this|the)\s+(?:system|app|platform|assistant|site)\b",
        r"\bwhat\s+data\s+do\s+you\s+use\b",
        r"\bwhere\s+do\s+you\s+get\s+(?:your\s+)?data\b",
        r"^\s*help(?:\s+me)?[\s!.,?]*$",
        r"آپ\s+کون\s+ہیں",
        r"آپ\s+کیا\s+کر\s+سکتے\s+ہیں",
        r"یہ\s+سسٹم\s+کیسے\s+کام\s+کرتا\s+ہے",
        r"^\s*مدد[\s!.,?؟]*$",
        # Roman Urdu: "aap kaun hain" (who are you), "kya kar sakte
        # ho" (what can you do), "yeh system/app kaise kaam karta hai".
        r"\b(?:aap|tum)\s+kaun\s+(?:hain|ho)\b",
        r"\bkya\s+kar\s+sakte\s+(?:ho|hain)\b",
        r"\b(?:yeh|ye|is)\s+(?:system|app|platform|assistant)\s+kaise\s+kaam\s+karta\s+hai\b",
        r"\bdata\s+kahan\s+se\s+(?:aata|ata)\s+hai\b",
        r"^\s*madad[\s!.,?]*$",
    )
)

_PERSONAL_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bwho\s+am\s+i\b",
        r"\bwhat\s+is\s+my\s+(?:name|email|phone|number|address|age|birthday|job|salary|password)\b",
        r"\bhow\s+old\s+am\s+i\b",
        r"\bwhere\s+do\s+i\s+live\b",
        r"\btell\s+me\s+about\s+myself\b",
        r"\bdo\s+you\s+know\s+me\b",
        r"\bmy\s+(?:name|email|phone|address|age|birthday|family|wife|husband|salary|income|expenses?|budget|loan|mortgage|savings|bank\s+balance|password)\b",
        r"\b(?:how\s+old\s+are\s+you|where\s+do\s+you\s+live|are\s+you\s+married|do\s+you\s+love\s+me)\b",
        r"میرا\s+نام",
        r"میں\s+کون\s+ہوں",
        r"میری\s+عمر",
        r"میرا\s+ای\s*میل",
        r"میری\s+تنخواہ",
        r"میرا\s+بینک",
        # Roman Urdu: "mera naam" (my name), "main kaun hoon" (who am
        # I), "meri umar/tankhwah" (my age/salary), "mera bank".
        r"\bmera\s+naam\b",
        r"\bmain\s+kaun\s+hoon\b",
        r"\bmeri\s+(?:umar|tankhwah|salary)\b",
        r"\bmera\s+(?:bank|email|phone|number)\b",
    )
)

# Strong off-topic intents win even when a financial word is present
# ("tell me a joke about revenue" is not a revenue question).
_STRONG_OFF_TOPIC_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\btell\s+(?:me\s+)?a\s+joke\b",
        r"\bjoke\b",
        r"\b(?:cricket|football|soccer)\b",
        r"\b(?:recipe|cook|cooking)\b",
        r"\b(?:write|fix|debug)\s+(?:me\s+)?(?:some\s+)?(?:python|javascript|code|sql|html)\b",
        r"\bcapital\s+of\b",
        r"\b(?:president|prime\s+minister)\s+of\b",
        r"\b(?:write|tell)\s+(?:me\s+)?a\s+(?:poem|story|song)\b",
        r"\bwho\s+won\s+(?:the|last)\b",
        r"\bwho\s+is\s+the\s+(?:ceo|chief\s+executive)\b",
        r"\bwhat\s+is\s+\d+\s*(?:\+|-|\*|/|plus|minus|times)\s*\d+\b",
        r"لطیفہ",
    )
)
# Weak off-topic words only count with no financial context, so a
# weather-risk finding question still routes as financial.
_OFF_TOPIC_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bweather\b",
        r"\bforecast\s+for\b",
        r"موسم",
    )
)


def _has_financial_context(lowered: str) -> bool:
    return any(word in lowered for word in _FINANCIAL_CONTEXT_WORDS)


def classify_non_stock_query(question: str) -> NonStockCategory | None:
    """Return non-stock category for greetings, system help, personal, or off-topic queries.

    Returns None for any stock, company, or general financial question so
    the normal verified analysis / LLM flow answers it.
    """
    clean = question.strip()
    if not clean:
        return None
    lowered = clean.lower()
    if _GREETING_ONLY.match(clean):
        return "greeting"
    if any(pattern.search(lowered) for pattern in _PERSONAL_PATTERNS):
        return "personal"
    if any(pattern.search(lowered) for pattern in _SYSTEM_PATTERNS):
        return "system"
    if any(pattern.search(lowered) for pattern in _STRONG_OFF_TOPIC_PATTERNS):
        return "off_topic"
    if not _has_financial_context(lowered) and any(
        pattern.search(lowered) for pattern in _OFF_TOPIC_PATTERNS
    ):
        return "off_topic"
    return None
