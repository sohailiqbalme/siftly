"""Unit tests for the fake LLM adapter and the NFR-9 call log (FR-11, M7-01, M7-07)."""

import logging

import pytest

from app.contracts.assistant import ExplanationStatement
from app.modules.m7_explain_verify.adapters.fake_llm_adapter import FakeLlmAdapter
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmDraft, LlmPrompt
from app.modules.m7_explain_verify.domain.call_log import log_llm_call, logger
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding

pytestmark = pytest.mark.unit


@pytest.fixture
def _enabled_call_logger(monkeypatch: pytest.MonkeyPatch) -> None:
    """Re-enable the call-log logger for this test.

    Alembic's fileConfig (alembic.ini) disables pre-existing loggers when a
    migration runs in-process, so a test that runs after an alembic upgrade
    would otherwise see no log records at all (same pattern as the M11
    email-sender tests).
    """
    monkeypatch.setattr(logger, "disabled", False)


def _prompt() -> LlmPrompt:
    """One synthetic TEST prompt: a finding plus a decimal evidence result."""
    return LlmPrompt(
        subject="Test Synthetic Corp finding RULE-001",
        evidence=[make_evidence(result="0.120000")],
        findings=[make_finding("RULE-001", triggered=True)],
    )


def test_fake_adapter_is_deterministic_and_evidence_faithful() -> None:
    """The same prompt gives the same draft, copying evidence values (M7-01)."""
    adapter = FakeLlmAdapter()
    first = adapter.explain(_prompt())
    second = adapter.explain(_prompt())
    assert first == second
    numbers = [s for s in first.statements if s.kind == "number"]
    assert len(numbers) == 1
    assert numbers[0].value == "0.120000"
    assert numbers[0].evidence_index == 0
    evaluative = [s for s in first.statements if s.kind == "evaluative"]
    assert len(evaluative) == 1
    assert evaluative[0].finding_id == "finding-RULE-001"
    assert evaluative[0].label == "risk_finding"


def test_fake_adapter_skips_non_decimal_evidence_results() -> None:
    """Free-text evidence results get no number statement (M7-01)."""
    adapter = FakeLlmAdapter()
    prompt = LlmPrompt(subject="Test", evidence=[make_evidence(result="test rule result")])
    draft = adapter.explain(prompt)
    assert [s for s in draft.statements if s.kind == "number"] == []


def test_fake_adapter_returns_the_override_draft_verbatim() -> None:
    """A test-supplied draft is returned unchanged (tamper tests use this)."""
    override = LlmDraft(
        statements=[
            ExplanationStatement(
                kind="number", text="Net margin is 0.99.", value="0.99", evidence_index=0
            )
        ]
    )
    adapter = FakeLlmAdapter(draft_override=override)
    assert adapter.explain(_prompt()) == override


def test_fake_adapter_call_record_declares_fake_values() -> None:
    """The call record names the fake model and a zero cost (M7-07)."""
    adapter = FakeLlmAdapter()
    prompt = _prompt()
    draft = adapter.explain(prompt)
    record = adapter.describe_call(prompt, draft, response_ms=2.5)
    assert record.model_name == "fake-llm-adapter"
    assert record.model_version == "1.0.0"
    assert record.tokens_used > 0
    assert record.response_ms == 2.5
    assert str(record.estimated_cost) == "0"
    assert record.currency == "USD"


def test_call_log_writes_one_structured_line(
    caplog: pytest.LogCaptureFixture,
    _enabled_call_logger: None,
) -> None:
    """The NFR-9 log line carries model, tokens, time and cost (M7-07)."""
    adapter = FakeLlmAdapter()
    prompt = _prompt()
    record = adapter.describe_call(prompt, adapter.explain(prompt), response_ms=1.0)
    with caplog.at_level(
        logging.INFO,
        logger="app.modules.m7_explain_verify.domain.call_log",
    ):
        log_llm_call(record)
    assert len(caplog.records) == 1
    message = caplog.records[0].message
    assert "llm_call" in message
    assert "model=fake-llm-adapter" in message
    assert "version=1.0.0" in message
    assert "tokens=" in message
    assert "estimated_cost=0 USD" in message
