"""RM-03 regression tests: LLM quota on every default-adapter path,
required deterministic notes surviving the LLM path, *_source handling
and period/duration/metric verification (AUD-002, AUD-003, AUD-030).

Controlled adapters only — no provider is ever called.
"""

import threading
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.contracts.assistant import ExplanationStatement, LlmCallRecord, VerifiedExplanation
from app.core.plain_format import DisplayContext
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    LlmDraft,
    LlmPrompt,
    LlmProviderError,
)
from app.modules.m7_explain_verify.domain.llm_quota import DailyLlmQuota
from tests.unit.m6_evidence.example_inputs import make_evidence, make_metric

pytestmark = pytest.mark.unit

NOTE = "That premise is not correct — the verified evidence shows the following."


class ControlledAdapter:
    """Counts calls; returns a fixed draft or raises a provider error."""

    model_name = "controlled-test-adapter"
    model_version = "test"

    def __init__(
        self,
        statements: list[ExplanationStatement] | None = None,
        *,
        fail: bool = False,
    ) -> None:
        self.calls = 0
        self.prompts: list[LlmPrompt] = []
        self._statements = statements or [
            ExplanationStatement(
                kind="number",
                text="Net margin for 2024-09-30 is 12.0%.",
                value="0.120000",
                evidence_index=0,
            )
        ]
        self._fail = fail

    def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
        del deadline_seconds
        self.calls += 1
        self.prompts.append(prompt)
        if self._fail:
            raise LlmProviderError("controlled", "http_503")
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


def _fallback() -> VerifiedExplanation:
    return VerifiedExplanation(
        answer_text=f"{NOTE} Net margin for the period ended 30 September 2024: 12.0%.",
        mode="deterministic_fallback",
        language="en",
        cited_evidence=[make_evidence(result="0.120000")],
        generated_at=datetime.now(UTC),
    )


def _explain(monkeypatch: pytest.MonkeyPatch, **kwargs: object) -> VerifiedExplanation:
    return m7_api.explain_evidence(
        subject="assistant answer",
        question="What is the net margin?",
        evidence=[make_evidence(result="0.120000")],
        contexts=[
            m7_api.EvidenceContext(
                metric_id="MET-005",
                metric_name="Net margin",
                period="2024-09-30",
                unit="ratio",
                period_type="annual",
            )
        ],
        language="en",
        fallback_explanation=_fallback(),
        required_notes=(NOTE,),
        **kwargs,  # type: ignore[arg-type]
    )


def test_default_adapter_path_acquires_quota_and_exhaustion_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AUD-002: explain_evidence resolving the default adapter still quotas."""
    adapter = ControlledAdapter()
    monkeypatch.setattr(m7_api, "_llm_quota", DailyLlmQuota(daily_cap=1))
    monkeypatch.setattr(m7_api, "build_default_llm_adapter", lambda: adapter)
    first = _explain(monkeypatch)
    assert first.mode == "llm_verified"
    assert adapter.calls == 1
    second = _explain(monkeypatch)
    assert second.mode == "deterministic_fallback"
    assert adapter.calls == 1  # exhausted: provider never called again
    assert NOTE in second.answer_text


def test_injected_adapter_is_exempt_and_deterministic_never_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = ControlledAdapter()
    monkeypatch.setattr(m7_api, "_llm_quota", DailyLlmQuota(daily_cap=0))
    injected = _explain(monkeypatch, adapter=adapter)
    assert injected.mode == "llm_verified"
    assert adapter.calls == 1
    monkeypatch.setattr(m7_api, "build_default_llm_adapter", lambda: adapter)
    with m7_api.deterministic_execution():
        deterministic = _explain(monkeypatch)
    assert deterministic.mode == "deterministic_fallback"
    assert adapter.calls == 1  # deterministic path never invokes the adapter
    assert NOTE in deterministic.answer_text


def test_failed_generation_counts_once_and_failover_does_not_recount(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One quota unit per logical generation, retries/failover included."""
    failing = ControlledAdapter(fail=True)
    monkeypatch.setattr(m7_api, "_llm_quota", DailyLlmQuota(daily_cap=1))
    monkeypatch.setattr(m7_api, "build_default_llm_adapter", lambda: failing)
    assert _explain(monkeypatch).mode == "deterministic_fallback"
    assert failing.calls == 1
    assert _explain(monkeypatch).mode == "deterministic_fallback"
    assert failing.calls == 1  # second generation blocked by quota, not retried


def test_quota_resets_next_day_and_is_concurrent_safe() -> None:
    today = [date(2026, 12, 23)]
    quota = DailyLlmQuota(daily_cap=2, today=lambda: today[0])
    assert quota.try_acquire() and quota.try_acquire()
    assert not quota.try_acquire()
    today[0] = date(2026, 12, 24)
    assert quota.try_acquire()

    concurrent = DailyLlmQuota(daily_cap=10)
    results: list[bool] = []
    threads = [
        threading.Thread(target=lambda: results.append(concurrent.try_acquire())) for _ in range(50)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(results) == 10


def test_required_note_readded_and_final_text_verified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AUD-003: a model omitting the correction cannot drop it."""
    adapter = ControlledAdapter()
    monkeypatch.setattr(m7_api, "_llm_quota", DailyLlmQuota(daily_cap=5))
    answer = _explain(monkeypatch, adapter=adapter)
    assert answer.mode == "llm_verified"
    assert answer.answer_text.startswith(NOTE)
    assert adapter.prompts[0].required_notes == (NOTE,)


def test_required_note_not_duplicated_when_model_includes_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = ControlledAdapter(
        [
            ExplanationStatement(kind="plain", text=NOTE),
            ExplanationStatement(
                kind="number",
                text="Net margin for 2024-09-30 is 12.0%.",
                value="0.120000",
                evidence_index=0,
            ),
        ]
    )
    monkeypatch.setattr(m7_api, "_llm_quota", DailyLlmQuota(daily_cap=5))
    answer = _explain(monkeypatch, adapter=adapter)
    assert answer.answer_text.count(NOTE) == 1


def test_tampered_llm_draft_falls_back_with_note(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = ControlledAdapter(
        [
            ExplanationStatement(
                kind="number",
                text="Net margin for 2024-09-30 is 99.0%.",
                value="0.990000",
                evidence_index=0,
            )
        ]
    )
    monkeypatch.setattr(m7_api, "_llm_quota", DailyLlmQuota(daily_cap=5))
    answer = _explain(monkeypatch, adapter=adapter)
    assert answer.mode == "deterministic_fallback"
    assert NOTE in answer.answer_text
    assert "99.0%" not in answer.answer_text


def test_source_inputs_are_not_observations() -> None:
    """AUD-030: *_source labels neither match statements nor support figures."""
    assert m7_api._items_match(  # noqa: SLF001 - regression pin for the helper
        {"revenue": Decimal("100")},
        {"revenue": "100", "revenue_source": "us-gaap:Revenues2024"},
    )
    evidence = [
        make_evidence(
            result="0.120000",
            inputs={"current.revenue_source": "concept-777"},
        )
    ]
    verified = m7_api.verify_statements(
        [ExplanationStatement(kind="plain", text="The concept count is 777.")],
        evidence,
    )
    assert verified.mode == "deterministic_fallback"


def test_wrong_period_duration_and_metric_block() -> None:
    evidence = [make_evidence(result="0.120000")]
    context = DisplayContext(
        metric_id="MET-005", unit="ratio", metric_name="Net margin", period_type="annual"
    )
    for text in (
        "Net margin for 2023-09-30 is 12.0%.",  # wrong period
        "Net margin for the three months ended 2024-09-30 is 12.0%.",  # wrong duration
        "Gross margin for 2024-09-30 is 12.0%.",  # wrong metric
        "Net margin for 2024-09-30 is $12.0%.",  # wrong currency/form
        "Net margin for 2024-09-30 is -12.0%.",  # wrong sign
    ):
        verified = m7_api.verify_statements(
            [ExplanationStatement(kind="number", text=text, value="0.120000", evidence_index=0)],
            evidence,
            None,
            [context],
            [date(2024, 9, 30)],
        )
        assert verified.mode == "deterministic_fallback", text
    ok = m7_api.verify_statements(
        [
            ExplanationStatement(
                kind="number",
                text="Net margin for the year ended 2024-09-30 is 12.0%.",
                value="0.120000",
                evidence_index=0,
            )
        ],
        evidence,
        None,
        [context],
        [date(2024, 9, 30)],
    )
    assert ok.mode == "llm_verified"


def test_result_period_types_ignores_source_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.contracts.canonical import FinancialStatement

    def statement(period_type: str, revenue: str) -> FinancialStatement:
        return FinancialStatement(
            statement_id=f"stmt-{period_type}",
            company_id="comp-test",
            filing_type="10-K" if period_type == "annual" else "10-Q",
            period_end=date(2024, 12, 31),
            period_type=period_type,  # type: ignore[arg-type]
            currency="USD",
            provider="SEC_EDGAR",
            filing_reference=f"accn-{period_type}",
            filed_at=datetime(2025, 1, 15, tzinfo=UTC),
            items={"revenue": Decimal(revenue)},
        )

    monkeypatch.setattr(
        m7_api,
        "list_valid_statements",
        lambda _db, _cid: [statement("annual", "100"), statement("quarterly", "25")],
    )
    metric = make_metric("MET-005", Decimal("0.12"), period_end=date(2024, 12, 31))
    metric = metric.model_copy(
        update={
            "evidence": make_evidence(
                result="0.12",
                inputs={
                    "current.revenue": "100",
                    "current.revenue_source": "us-gaap:Revenues",
                },
            )
        }
    )
    types = m7_api.result_period_types(object(), "comp-test", [metric])  # type: ignore[arg-type]
    assert types[id(metric)] == "annual"
