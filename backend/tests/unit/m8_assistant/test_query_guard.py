"""Unit tests for the M8 non-stock query guard and beginner-friendly replies."""

from unittest.mock import MagicMock, patch

import pytest

from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant.domain.query_guard import classify_non_stock_query
from tests.unit.m8_assistant.test_api import COMPANY_ID, USER, _scope_passing

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("hi", "greeting"),
        ("Hello!", "greeting"),
        ("Assalam o alaikum", "greeting"),
        ("Thanks!", "greeting"),
        ("سلام", "greeting"),
        ("Who are you?", "system"),
        ("What can you do?", "system"),
        ("How does this system work?", "system"),
        ("help", "system"),
        ("آپ کون ہیں؟", "system"),
        ("What is my name?", "personal"),
        ("Who am I?", "personal"),
        ("What is my email address?", "personal"),
        ("Where do I live?", "personal"),
        ("میرا نام کیا ہے؟", "personal"),
        ("Tell me a joke.", "off_topic"),
        ("What is the weather today?", "off_topic"),
        ("Write me python code.", "off_topic"),
        ("How is profitability and cash flow?", None),
        ("Is this company profitable?", None),
        ("What is the weather risk to company revenue?", None),
    ],
)
def test_query_guard_classifies_non_stock_without_blocking_finance(
    question: str, expected: str | None
) -> None:
    """Non-stock queries classify cleanly while financial questions stay in the stock flow."""
    assert classify_non_stock_query(question) == expected


def test_ask_handles_greeting_system_and_personal_in_en_and_ur() -> None:
    """Greetings, system help, personal, and off-topic queries answer cleanly without LLM."""
    db = MagicMock()
    with (
        _scope_passing(),
        patch.object(m8_api, "has_llm_provider", side_effect=AssertionError("must not call LLM")),
        patch.object(m8_api, "build_report", side_effect=AssertionError("must not load report")),
    ):
        greet = m8_api.ask_question(db, USER, COMPANY_ID, "Hello!")
        assert greet.answer.mode == "deterministic_fallback"
        assert "stock analysis assistant" in greet.answer.answer_text

        system = m8_api.ask_question(db, USER, COMPANY_ID, "What can you do?")
        assert system.answer.mode == "deterministic_fallback"
        assert "Simple explanations" in system.answer.answer_text

        personal = m8_api.ask_question(db, USER, COMPANY_ID, "What is my name?")
        assert personal.answer.mode == "scope_declined"
        assert "personal questions" in personal.answer.answer_text

        personal_ur = m8_api.ask_question(db, USER, COMPANY_ID, "میرا نام کیا ہے؟", language="ur")
        assert personal_ur.answer.mode == "scope_declined"
        assert personal_ur.answer.language == "ur"
        assert "ذاتی سوالات" in personal_ur.answer.answer_text

        off_topic = m8_api.ask_question(db, USER, COMPANY_ID, "What is the weather?")
        assert off_topic.answer.mode == "deterministic_fallback"
        assert "can't answer that question" in off_topic.answer.answer_text
