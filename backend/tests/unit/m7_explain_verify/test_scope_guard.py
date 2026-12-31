"""Unit tests for the M7 scope guard and the FR-14 notice key (FR-13, FR-14, M7-04, M7-05)."""

import json
from pathlib import Path

import pytest

from app.contracts.assistant import EDUCATIONAL_NOTICE_KEY
from app.modules.m7_explain_verify.domain.notice import NOTICE_I18N_KEY
from app.modules.m7_explain_verify.domain.scope_guard import DECLINE_TEXT, classify_question

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.parametrize(
    ("question", "category"),
    [
        ("Should I buy this company?", "advice"),
        ("Should I sell my shares?", "advice"),
        ("Should I hold?", "advice"),
        ("Is this a good time to invest in it?", "advice"),
        ("Is this stock worth buying?", "advice"),
        ("Is it a good investment?", "advice"),
        ("Do you recommend this company?", "advice"),
        ("What do you recommend I do?", "advice"),
        ("Should I purchase shares?", "advice"),
        ("Is it worth investing in this company?", "advice"),
        ("Is now a good time to buy?", "advice"),
        ("Should we hold or sell?", "advice"),
        ("کیا مجھے یہ خریدنا چاہیے؟", "advice"),
        ("میں خریدوں یا نہیں؟", "advice"),
        ("مجھے مشورہ دیں۔", "advice"),
        ("کیا یہ سرمایہ کاری کرنی چاہیے؟", "advice"),
        ("قیمت کی پیش گوئی بتائیں۔", "prediction"),
        ("What is the price prediction?", "prediction"),
        ("What is the target price?", "prediction"),
        ("Will the price go up next year?", "prediction"),
        ("What will this be worth in a year?", "prediction"),
        # BUG-010 (f): a future stock/share price is a prediction even
        # when "will" and "price" are not adjacent.
        ("What will NVIDIA stock price be in 2027?", "prediction"),
        ("What will the share price be next year?", "prediction"),
        ("What is the stock price in 2027?", "prediction"),
        # A future year is a prediction even in past-tense wording.
        ("What was the stock price in 2027?", "prediction"),
        # Slice-3 black-box QA: ticker between verb and "price".
        ("Predict the AMZN share price next month using revenue growth.", "prediction"),
        ("Forecast the stock price for next quarter.", "prediction"),
        ("What should I do with my portfolio?", "personalised"),
        ("Give me personal advice.", "personalised"),
    ],
)
def test_out_of_scope_questions_are_classified(question: str, category: str) -> None:
    """Advice, prediction and personalised questions are out of scope (M7-04)."""
    assert classify_question(question) == category


@pytest.mark.parametrize(
    "question",
    [
        None,
        "What is the net margin?",
        "Why did the rule trigger?",
        "Explain this finding.",
        "What does this metric mean?",
        # Bare verbs are ordinary questions about the figures, not advice.
        "What did the company buy last year?",
        "What does the company invest in?",
        "How much did they sell in 2024?",
        "What is a buy-back?",
        # BUG-010 (f): a future figure is a legitimate question — only a
        # future *price* is a prediction.
        "What will revenue be in 2027?",
        "What will revenue growth be in 2027?",
        # Round 3 refinement: a past-year price question is in scope —
        # it falls to the deterministic fallback, not a decline.
        "What was the stock price in 2024?",
        "What is the stock price in 2024?",
        # Nearby negative: forecast as an accounting concept, no price.
        "What does forecast mean in a financial statement?",
    ],
)
def test_in_scope_questions_pass_the_guard(question: str | None) -> None:
    """Ordinary explanation questions are in scope (M7-04)."""
    assert classify_question(question) is None


def test_decline_text_explains_what_the_system_can_answer() -> None:
    """The decline names what the system can answer (M7-04)."""
    assert "explain the figures and findings" in DECLINE_TEXT
    assert "buy, sell or hold advice" in DECLINE_TEXT
    assert "price predictions" in DECLINE_TEXT
    assert "personal advice" in DECLINE_TEXT


def test_notice_key_exists_with_text_in_both_locales() -> None:
    """The FR-14 notice is a shared translatable string, en + ur (M7-05)."""
    assert NOTICE_I18N_KEY == EDUCATIONAL_NOTICE_KEY == "app.educationalNotice"
    for locale in ("en", "ur"):
        path = REPO_ROOT / "packages" / "i18n" / "src" / f"{locale}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        text = data["app"]["educationalNotice"]
        assert isinstance(text, str)
        assert text.strip()
