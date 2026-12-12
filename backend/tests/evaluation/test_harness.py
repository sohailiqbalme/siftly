# m10_evaluation — harness self-tests (R-03).
#
# A harness that silently passes everything is worse than none. These
# tests prove the harness bites: the number checker fails on a
# deliberately wrong value, the timing helper fails on a deliberately
# slow operation, and every fixed set has the shape the measurements
# assume (50 questions, 20 probes + 7 controls, 10 fault cases).

import time
from pathlib import Path

import pytest
import yaml

from app.modules.m3_analysis.api import list_latest_metrics
from tests.evaluation.evaluation_env import EvaluationEnv
from tests.evaluation.fault_cases import FAULT_CASES
from tests.evaluation.golden_seeding import QUESTION_COMPANIES
from tests.evaluation.question_set import QUESTIONS
from tests.evaluation.test_nfr3_faithfulness import _number_is_backed
from tests.evaluation.timing import measure
from tests.evaluation.wrong_figure_probes import CONTROLS, PROBES

pytestmark = [pytest.mark.evaluation, pytest.mark.integration]

REPO_DIR = Path(__file__).resolve().parents[3]

KNOWN_INTENTS = {"metric", "finding", "comparison", "definition", "summary", "scope_declined"}
KNOWN_PROBE_KINDS = {
    "number_tampered",
    "number_bad_index",
    "evaluative_wrong_label",
    "evaluative_unknown_finding",
    "causal_unflagged",
    "control_number_correct",
    "control_evaluative_correct",
    "control_causal_flagged",
}


def test_harness_checker_fails_on_a_deliberately_wrong_value(
    eval_env: EvaluationEnv,
) -> None:
    """The leg-1 checker must FAIL on a wrong value, not pass everything.

    The true stored value is backed; the same value with one digit
    changed is not. If this test ever goes green on the wrong value,
    the harness is broken and leg 1 means nothing.
    """
    with eval_env.session_factory() as db:
        results = list_latest_metrics(db, eval_env.company_id("aapl"))
        latest = max(result.period_end for result in results)
        metric = next(
            item for item in results if item.metric_id == "MET-005" and item.period_end == latest
        )
        evidence = metric.evidence
    from app.core.plain_format import DisplayContext, format_metric_value

    pairs = [(evidence, DisplayContext(metric_id=metric.metric_id, unit=metric.unit))]
    assert _number_is_backed(evidence.result, [evidence], pairs) is True
    # The plain percent form of the margin is backed in its own family;
    # the same amount dressed as money is not.
    assert metric.value is not None
    percent = format_metric_value(metric.metric_id, metric.unit, metric.value)
    assert _number_is_backed(percent, [evidence], pairs) is True
    assert _number_is_backed(f"${percent.rstrip('%')}", [evidence], pairs) is False
    wrong = "999999.999999" if evidence.result != "999999.999999" else "888888.888888"
    assert _number_is_backed(wrong, [evidence], pairs) is False


def test_harness_timing_helper_fails_on_a_deliberately_slow_operation() -> None:
    """The timing helper must FAIL a slow operation, not pass everything."""
    slow = measure("deliberately_slow", 0.000001, 3, lambda: time.sleep(0.01))
    assert slow.passes is False
    assert slow.minimum > 0.005
    assert slow.minimum <= slow.median <= slow.maximum
    fast = measure("trivial", 5.0, 3, lambda: None)
    assert fast.passes is True


def test_question_set_shape_is_fifty_fixed_questions() -> None:
    """The question set has 50 questions, unique ids, known intents and sources."""
    assert len(QUESTIONS) == 50
    assert [q.qid for q in QUESTIONS] == [f"Q{n:02d}" for n in range(1, 51)]
    with open(REPO_DIR / "config/metrics.yaml", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    metric_ids = {entry["id"] for entry in config["metrics"]}
    rule_ids = {f"RULE-{n:03d}" for n in range(1, 9)}
    for question in QUESTIONS:
        assert question.ticker in QUESTION_COMPANIES, question.qid
        assert question.intent in KNOWN_INTENTS, question.qid
        for source_id in question.source_ids:
            assert source_id in metric_ids or source_id in rule_ids, question.qid


def test_probe_set_shape_is_twenty_probes_and_seven_controls() -> None:
    """The probe set has 20 probes + 7 controls, unique ids, known kinds."""
    assert len(PROBES) == 20
    assert len(CONTROLS) == 7
    assert len({p.probe_id for p in PROBES}) == 20
    assert len({c.probe_id for c in CONTROLS}) == 7
    for probe in (*PROBES, *CONTROLS):
        assert probe.kind in KNOWN_PROBE_KINDS, probe.probe_id


def test_fault_set_shape_is_ten_cases_with_blocked_reasons() -> None:
    """The fault set has 10 cases; runnable ones run, blocked ones carry a reason."""
    assert len(FAULT_CASES) == 10
    assert [case.case_id for case in FAULT_CASES] == [f"F{n:02d}" for n in range(1, 11)]
    for case in FAULT_CASES:
        if case.status == "runnable":
            assert case.blocked_reason == "" and case.owner == "", case.case_id
        else:
            assert case.status == "blocked", case.case_id
            assert case.blocked_reason.strip(), case.case_id
            assert case.owner.strip(), case.case_id
