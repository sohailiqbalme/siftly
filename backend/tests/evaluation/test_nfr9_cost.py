# m10_evaluation — NFR-9 cost and observability measurement (R-09).
#
# The M7 call log is the measurement: every LLM call writes one
# `llm_call` line with model, version, tokens, response time and
# estimated cost. This test runs a real explanation and a real question,
# captures those lines, and reports the cost per analysis and per
# question. With the fake adapter the cost is zero — reported as zero
# with the reason (the fake costs nothing; no price is invented). The
# real-provider budget stays TODO(supervisor).
#
# A deterministic question makes no LLM call at all: the assistant
# answers from verified drafts (M8) and the scope guard is a keyword
# check (M7), so since review Round 2 (M03) the question phase is
# measured as zero calls, zero cost — the report build the old scope
# check triggered is gone by design.

import logging
import re
from decimal import Decimal

import pytest

from app.modules.m7_explain_verify.adapters.fake_llm_adapter import FakeLlmAdapter
from app.modules.m7_explain_verify.api import explain_report
from app.modules.m7_explain_verify.domain.call_log import logger as call_log_logger
from app.modules.m8_assistant.api import ask_question
from tests.evaluation.evaluation_env import EvaluationEnv

pytestmark = [pytest.mark.evaluation, pytest.mark.integration]

_CALL_LOG = "app.modules.m7_explain_verify.domain.call_log"
_CALL_LINE = re.compile(
    r"llm_call model=(\S+) version=(\S+) tokens=(\d+) "
    r"response_ms=([\d.]+) estimated_cost=(\S+) (\S+)"
)


def _call_records(caplog_text: str) -> list[dict[str, str]]:
    """Parse llm_call lines out of the captured log text."""
    return [
        {
            "model": match.group(1),
            "version": match.group(2),
            "tokens": match.group(3),
            "response_ms": match.group(4),
            "estimated_cost": match.group(5),
            "currency": match.group(6),
        }
        for match in _CALL_LINE.finditer(caplog_text)
    ]


def test_nfr9_call_log_records_model_tokens_time_and_cost(
    eval_env: EvaluationEnv,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """NFR-9: model, version, tokens, response time and cost are logged per call."""
    # Alembic's fileConfig disables pre-existing loggers when the fixture
    # runs the migration in-process — re-enable this logger first (the
    # same pattern as the M11 email-sender log test).
    monkeypatch.setattr(call_log_logger, "disabled", False)
    with eval_env.session_factory() as db:
        with caplog.at_level(logging.INFO, logger=_CALL_LOG):
            # Explicit fake: with no provider keys the default path is the
            # deterministic fallback and makes no LLM call to log.
            explain_report(db, eval_env.company_id("aapl"), adapter=FakeLlmAdapter())
        analysis_calls = _call_records(caplog.text)
        assert 1 <= len(analysis_calls) <= 3, analysis_calls  # bounded regeneration, each logged
        caplog.clear()
        with caplog.at_level(logging.INFO, logger=_CALL_LOG):
            ask_question(
                db,
                eval_env.user,
                eval_env.company_id("aapl"),
                "What is the net margin of AAPL in 2024?",
            )
        question_calls = _call_records(caplog.text)
    for record in analysis_calls:
        assert record["model"] == "fake-llm-adapter", record
        assert record["version"] == "1.0.0", record
        assert int(record["tokens"]) > 0, record
        assert float(record["response_ms"]) >= 0, record
        assert Decimal(record["estimated_cost"]) == Decimal("0"), record
    # A deterministic question makes no LLM call (M03): the scope guard
    # is a keyword check and the answer is a verified draft, so the
    # question phase logs nothing and costs nothing.
    assert question_calls == [], question_calls
    analysis_cost = sum(Decimal(r["estimated_cost"]) for r in analysis_calls)
    question_cost = sum(Decimal(r["estimated_cost"]) for r in question_calls)
    assert question_cost == Decimal("0")
    print(
        f"\nEVAL-RESULT nfr9 cost_per_analysis={analysis_cost} "
        f"(calls={len(analysis_calls)}, model={analysis_calls[0]['model']} "
        f"v{analysis_calls[0]['version']}, tokens={analysis_calls[0]['tokens']}, "
        f"response_ms={analysis_calls[0]['response_ms']}) "
        f"cost_per_question={question_cost} (calls={len(question_calls)}, "
        f"tokens=0) — zero because the fake "
        "adapter costs nothing; real-provider budget is TODO(supervisor)"
    )
