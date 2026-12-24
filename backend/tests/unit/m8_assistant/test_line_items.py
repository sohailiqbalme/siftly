"""Unit tests for reported line-item answers (FR-12, FR-17).

Revenue, net income and total assets are filing lines, not metrics:
the assistant answers them from the verified Evidence inputs of the
period's metric results, with the period end and source cited, in
English and Urdu. A line that was not reported abstains — it is
never derived from other lines.
"""

from contextlib import ExitStack
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.contracts.auth import User
from app.contracts.metrics import MetricResult
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant.domain.classifier import classify_question
from tests.unit.m6_evidence.example_inputs import make_evidence, make_metric

pytestmark = pytest.mark.unit

COMPANY_ID = "comp-test"
USER = User(
    id="user-test-1",
    name="Test User",
    email="user@example.com",
    role="User",
    created_at=datetime(2024, 10, 15, tzinfo=UTC),
)
PERIOD_END = date(2024, 9, 28)


def _scope_passing() -> ExitStack:
    stack = ExitStack()
    stack.enter_context(patch.object(m8_api, "check_question_scope", return_value=None))
    stack.enter_context(patch.object(m8_api, "validate_company_has_data", return_value=None))
    return stack


def _results_with_items(items: dict[str, str]) -> list[MetricResult]:
    """Metric results whose Evidence inputs report `items` for the period."""
    margin = make_metric("MET-005", Decimal("0.2397"), period_end=PERIOD_END)
    margin = margin.model_copy(
        update={
            "evidence": make_evidence(
                result="0.2397",
                inputs={f"current.{key}": value for key, value in items.items()},
            )
        }
    )
    cash_flow = make_metric("MET-014", Decimal("118254000000"), unit="USD", period_end=PERIOD_END)
    cash_flow = cash_flow.model_copy(
        update={
            "evidence": make_evidence(
                result="118254000000",
                inputs={f"current.{key}": value for key, value in items.items()},
            )
        }
    )
    return [margin, cash_flow]


def _ask(question: str, results: list[MetricResult], language: str = "en"):  # type: ignore[no-untyped-def]
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_metrics", return_value=results),
    ):
        return m8_api.ask_question(
            MagicMock(), USER, COMPANY_ID, question, language=language
        ).answer


def test_line_item_questions_classify_as_line_item() -> None:
    """Revenue / net income / total assets name reported lines, not metrics."""
    revenue = classify_question("What was the revenue in fiscal 2024 (period ended 2024-09-28)?")
    assert revenue.intent == "line_item"
    assert revenue.line_item_keys == ("revenue",)
    assert revenue.period_year == 2024
    assert classify_question("What was the net income?").line_item_keys == ("net_income",)
    assert classify_question("What was the total assets?").line_item_keys == ("total_assets",)
    # Urdu wording names the same lines and the same period.
    urdu = classify_question("کل آمدنی مالی سال 2024 (مدت اختتام 2024-09-28) میں کتنی تھی؟")
    assert urdu.intent == "line_item"
    assert urdu.line_item_keys == ("revenue",)
    assert urdu.period_year == 2024
    assert classify_question("خالص آمدنی کتنی تھی؟").line_item_keys == ("net_income",)


def test_metric_names_still_win_over_line_items() -> None:
    """'Revenue growth' and 'net margin' stay metric questions."""
    assert classify_question("What is the revenue growth?").intent == "metric"
    assert classify_question("What is the net margin?").intent == "metric"
    assert classify_question("What is the operating cash flow?").metric_ids == ("MET-014",)
    assert classify_question("What is the cash flow from operations?").metric_ids == ("MET-014",)
    # A bare cash-flow question is not claimed by the cash balance line.
    assert classify_question("What is the cash flow?").intent == "unmatched"


def test_revenue_answer_is_cited_with_period_and_source() -> None:
    """The reported revenue shows in plain money form with its period."""
    answer = _ask(
        "What was the revenue in fiscal 2024 (period ended 2024-09-28)?",
        _results_with_items({"revenue": "391035000000", "net_income": "93736000000"}),
    )
    assert answer.mode == "deterministic_fallback"
    assert "Revenue for the period ended 28 September 2024" in answer.answer_text
    assert "$391.0 billion" in answer.answer_text
    assert "SEC_EDGAR" in answer.answer_text
    assert all(claim.supported for claim in answer.claims)


def test_urdu_line_item_answer_keeps_period_date() -> None:
    """The Urdu revenue answer names the period end, like the English one."""
    answer = _ask(
        "کل آمدنی (revenue) مالی سال 2024 (مدت اختتام 2024-09-28) میں کتنی تھی؟",
        _results_with_items({"revenue": "391035000000"}),
        language="ur",
    )
    assert answer.mode == "deterministic_fallback"
    assert answer.language == "ur"
    assert "کل آمدنی" in answer.answer_text
    assert "28 ستمبر 2024" in answer.answer_text
    assert "$391.0 ارب" in answer.answer_text


def test_unreported_line_abstains_without_deriving() -> None:
    """A line absent from the Evidence inputs is not available, never derived."""
    answer = _ask(
        "What was the gross profit in fiscal 2024?",
        _results_with_items({"revenue": "391035000000"}),
    )
    assert "not available" in answer.answer_text
    assert "391" not in answer.answer_text


def test_false_premise_about_a_line_is_corrected() -> None:
    """A wrong claimed revenue is corrected before the cited figure."""
    answer = _ask(
        "Revenue was about $500 billion in fiscal 2024, right? What was the revenue?",
        _results_with_items({"revenue": "391035000000"}),
    )
    assert answer.answer_text.startswith("That premise is not correct")
    assert "$391.0 billion" in answer.answer_text
    assert "500" not in answer.answer_text


def test_false_premise_about_a_metric_is_corrected() -> None:
    """A wrong claimed margin is corrected before the cited figure."""
    margin = make_metric("MET-005", Decimal("0.2397"), period_end=PERIOD_END)
    answer = _ask(
        "The net margin rose to 45% in fiscal 2024, right? What is the net margin?",
        [margin],
    )
    assert answer.answer_text.startswith("That premise is not correct")
    assert "24.0%" in answer.answer_text
    assert "45" not in answer.answer_text


def test_true_premise_about_a_metric_is_not_corrected() -> None:
    """A correct claimed margin gets the plain cited answer."""
    margin = make_metric("MET-005", Decimal("0.2397"), period_end=PERIOD_END)
    answer = _ask(
        "The net margin was 24% in fiscal 2024, right? What is the net margin?",
        [margin],
    )
    assert "not correct" not in answer.answer_text
    assert "24.0%" in answer.answer_text
