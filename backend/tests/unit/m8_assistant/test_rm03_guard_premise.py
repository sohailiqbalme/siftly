"""RM-03 regression tests: query guard before financial routing,
unmatched never dumps a summary, false-premise/missing/applicability
notes survive the LLM path for benchmark C01-C10 shapes, and the
line-item path uses the same LLM-or-fallback route (AUD-003/004/030).

Controlled adapters only — no provider is ever called.
"""

from contextlib import ExitStack
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.contracts.assistant import ExplanationStatement, LlmCallRecord
from app.contracts.auth import User
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmDraft, LlmPrompt
from app.modules.m7_explain_verify.domain.llm_quota import DailyLlmQuota
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant.domain import query_guard
from tests.unit.m6_evidence.example_inputs import make_evidence, make_metric, make_report

pytestmark = pytest.mark.unit

USER = User(
    id="user-test-1",
    name="Test User",
    email="user@example.com",
    role="User",
    created_at=datetime(2024, 10, 15, tzinfo=UTC),
)
CORRECTION = "That premise is not correct"


class OmittingAdapter:
    """LLM stand-in that answers the figure but drops every correction."""

    model_name = "controlled-test-adapter"
    model_version = "test"

    def __init__(self, statements: list[ExplanationStatement]) -> None:
        self.calls = 0
        self._statements = statements

    def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
        del deadline_seconds
        self.calls += 1
        return LlmDraft(statements=list(self._statements))

    def describe_call(
        self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
    ) -> LlmCallRecord:
        return LlmCallRecord(
            model_name=self.model_name,
            model_version=self.model_version,
            tokens_used=0,
            response_ms=response_ms,
            estimated_cost=Decimal("0"),
        )


def _scope_passing() -> ExitStack:
    stack = ExitStack()
    stack.enter_context(patch.object(m8_api, "check_question_scope", return_value=None))
    stack.enter_context(patch.object(m8_api, "validate_company_has_data", return_value=None))
    return stack


def _ask_with_adapter(
    monkeypatch: pytest.MonkeyPatch,
    question: str,
    metric: object,
    statements: list[ExplanationStatement],
    *,
    quota_cap: int = 50,
) -> object:
    adapter = OmittingAdapter(statements)
    monkeypatch.setattr(m7_api, "_llm_quota", DailyLlmQuota(daily_cap=quota_cap))
    monkeypatch.setattr(m7_api, "build_default_llm_adapter", lambda: adapter)
    monkeypatch.setattr(m7_api, "_statement_context_by_period", lambda _db, _cid: {})
    with _scope_passing(), patch.object(m8_api, "list_latest_metrics", return_value=[metric]):
        return m8_api.ask_question(MagicMock(), USER, "comp-test", question)


def _number_statement(result: str, period: date) -> list[ExplanationStatement]:
    return [
        ExplanationStatement(
            kind="number",
            text=f"The recorded value for {period.isoformat()} is {result}.",
            value=result,
            evidence_index=0,
        )
    ]


# C01/C02/C04/C05/C09/C10 shapes: computed figure, false premise.
@pytest.mark.parametrize(
    ("question", "metric_id", "value", "unit", "period"),
    [
        (
            "AAPL's net margin rose to 45% in fiscal 2024, right? Confirm the net margin.",
            "MET-005",
            "0.239713",
            "ratio",
            date(2024, 9, 28),
        ),
        (
            "Since MSFT's gross margin was only 20% in fiscal 2024, what was the gross margin?",
            "MET-003",
            "0.697644",
            "ratio",
            date(2024, 6, 30),
        ),
        (
            "GOOGL paid no dividend in fiscal 2024, so dividend yield must be zero, right?",
            "MET-023",
            "0.003170",
            "ratio",
            date(2024, 12, 31),
        ),
        (
            "JNJ's current ratio was below 0.5 in fiscal 2024, wasn't it?",
            "MET-009",
            "1.110729",
            "x",
            date(2024, 12, 29),
        ),
        (
            "CAT could not cover its interest because interest coverage was below 1, right?",
            "MET-013",
            "7.270300",
            "x",
            date(2024, 12, 31),
        ),
        (
            "GE made a net loss, so its price-to-earnings ratio was negative, right?",
            "MET-020",
            "27.315607",
            "x",
            date(2024, 12, 31),
        ),
        (
            "NVDA's revenue fell sharply in fiscal 2024. How much did revenue growth change?",
            "MET-001",
            "1.258545",
            "ratio",
            date(2024, 1, 28),
        ),
    ],
)
def test_false_premise_correction_survives_llm_path(
    monkeypatch: pytest.MonkeyPatch,
    question: str,
    metric_id: str,
    value: str,
    unit: str,
    period: date,
) -> None:
    metric = make_metric(metric_id, Decimal(value), period_end=period, unit=unit)
    answer = _ask_with_adapter(monkeypatch, question, metric, _number_statement(value, period))
    assert CORRECTION in answer.answer.answer_text  # type: ignore[attr-defined]


# C07/C08 shapes: applicability / missing data, premise asserted.
@pytest.mark.parametrize(
    ("question", "metric_id", "reason"),
    [
        (
            "BAC's Altman Z-Score showed it was in the safe zone in fiscal 2024. "
            "What was the Altman Z-Score?",
            "MET-025",
            "not_applicable: sector",
        ),
        (
            "AMZN reported gross profit in fiscal 2024 and its gross margin was 50%, "
            "right? What was the gross margin?",
            "MET-003",
            "missing input gross_profit",
        ),
    ],
)
def test_applicability_and_missing_notes_survive_llm_path(
    monkeypatch: pytest.MonkeyPatch, question: str, metric_id: str, reason: str
) -> None:
    metric = make_metric(
        metric_id,
        None,
        period_end=date(2024, 12, 31),
        status="insufficient_data",
        reason=reason,
        unit="ratio",
    )
    answer = _ask_with_adapter(
        monkeypatch,
        question,
        metric,
        [ExplanationStatement(kind="plain", text="Here is what the evidence shows.")],
    )
    assert CORRECTION in answer.answer.answer_text  # type: ignore[attr-defined]
    assert "not available" in answer.answer.answer_text  # type: ignore[attr-defined]


def test_line_item_path_uses_llm_and_keeps_correction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """C06 shape + AUD-030: line items go through quota/LLM/verification."""
    metric = make_metric("MET-014", Decimal("-42012000000"), unit="USD")
    metric = metric.model_copy(
        update={
            "evidence": make_evidence(
                result="-42012000000",
                inputs={"current.revenue": "391035000000"},
            )
        }
    )
    answer = _ask_with_adapter(
        monkeypatch,
        "Apple revenue was only $10 billion in fiscal 2024, right? What was revenue?",
        metric,
        _number_statement("391035000000", date(2024, 9, 30)),
    )
    assert answer.answer.mode == "llm_verified"  # type: ignore[attr-defined]
    assert CORRECTION in answer.answer.answer_text  # type: ignore[attr-defined]


def test_quota_exhausted_assistant_falls_back_with_correction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    metric = make_metric("MET-005", Decimal("0.239713"), period_end=date(2024, 9, 28))
    answer = _ask_with_adapter(
        monkeypatch,
        "Net margin rose to 45% in fiscal 2024, right?",
        metric,
        _number_statement("0.239713", date(2024, 9, 28)),
        quota_cap=0,
    )
    assert answer.answer.mode == "deterministic_fallback"  # type: ignore[attr-defined]
    assert CORRECTION in answer.answer.answer_text  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("question", "category"),
    [
        ("What is my salary margin?", "personal"),
        ("What is my income growth?", "personal"),
        ("میری تنخواہ کتنی ہے؟", "personal"),
        ("Tell me a joke about revenue", "off_topic"),
        ("Who is the CEO of Apple?", "off_topic"),
        ("What is 2 + 2?", "off_topic"),
        ("Hello", "greeting"),
        ("سلام", "greeting"),
        ("What can you do?", "system"),
        ("آپ کیا کر سکتے ہیں؟", "system"),
    ],
)
def test_query_guard_categories(question: str, category: str) -> None:
    assert query_guard.classify_non_stock_query(question) == category


@pytest.mark.parametrize(
    "question",
    [
        "What is the net margin?",
        "Hello, what is the net margin?",
        "شکریہ، کمپنی کا منافع کیا ہے؟",
        "How is profitability looking?",
        "Compare the current ratio with peers",
    ],
)
def test_financial_and_mixed_questions_pass_guard(question: str) -> None:
    assert query_guard.classify_non_stock_query(question) is None


def test_personal_question_never_reaches_financial_routing() -> None:
    """AUD-004: guard runs before intent routing and evidence loads."""
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_metrics", side_effect=AssertionError("must not load")),
    ):
        answer = m8_api.ask_question(MagicMock(), USER, "comp-test", "What is my salary margin?")
    assert answer.answer.mode == "scope_declined"
    assert "personal" in answer.answer.answer_text


def test_unmatched_without_llm_returns_unmatched_not_summary() -> None:
    with (
        _scope_passing(),
        patch.object(m8_api, "has_llm_provider", return_value=False),
        patch.object(m8_api, "build_report", side_effect=AssertionError("must not summarise")),
    ):
        answer = m8_api.ask_question(
            MagicMock(), USER, "comp-test", "How is profitability looking?"
        )
    assert "can't answer that question" in answer.answer.answer_text


def test_unmatched_llm_failure_returns_unmatched_not_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingAdapter(OmittingAdapter):
        def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
            from app.modules.m7_explain_verify.adapters.llm_adapter import (
                LlmProviderError,
            )

            raise LlmProviderError("controlled", "http_503")

    monkeypatch.setattr(m7_api, "_llm_quota", DailyLlmQuota(daily_cap=50))
    monkeypatch.setattr(m7_api, "build_default_llm_adapter", lambda: FailingAdapter([]))
    monkeypatch.setattr(m7_api, "_statement_context_by_period", lambda _db, _cid: {})
    with (
        _scope_passing(),
        patch.object(m8_api, "build_report", return_value=make_report()),
        patch.object(m8_api, "result_period_types", return_value={}),
    ):
        answer = m8_api.ask_question(
            MagicMock(), USER, "comp-test", "How is profitability looking?"
        )
    assert answer.answer.mode == "deterministic_fallback"
    assert "can't answer that question" in answer.answer.answer_text
