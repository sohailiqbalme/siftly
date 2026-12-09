# m10_evaluation — NFR-2 performance measurement (R-02).
#
# Three operations against the real backend (in-process TestClient, seeded
# SQLite): a saved report opens, a new analysis runs, an assistant answer
# comes back with verification. Percentiles, not one lucky run: the report
# and analysis bars are maxima, the assistant bar is the 90th percentile
# over 10 runs. The conditions are printed with the numbers and stated in
# the evaluation report.

import pytest

from tests.evaluation.evaluation_env import EvaluationEnv
from tests.evaluation.timing import CONDITIONS_TEMPLATE, TimingSummary, measure

pytestmark = [pytest.mark.evaluation, pytest.mark.integration]

# The NFR-2 bars, written in the test (SRS §5, provisional).
REPORT_TARGET_SECONDS = 5.0
ANALYSIS_TARGET_SECONDS = 30.0
ASSISTANT_TARGET_SECONDS = 15.0


def test_nfr2_saved_report_new_analysis_and_assistant_answer(
    eval_env: EvaluationEnv,
) -> None:
    """NFR-2: report <= 5s, new analysis <= 30s, assistant p90 <= 15s."""
    client = eval_env.client
    aapl_id = eval_env.company_id("aapl")

    def _open_saved_report() -> None:
        response = client.get(f"/api/v1/evidence/companies/{aapl_id}")
        assert response.status_code == 200, response.text

    def _run_new_analysis() -> None:
        response = client.post(f"/api/v1/analysis/companies/{aapl_id}")
        assert response.status_code == 201, response.text

    def _ask_assistant() -> None:
        response = client.post(
            f"/api/v1/assistant/companies/{aapl_id}/ask",
            json={"question": "What is the net margin of AAPL in 2024?"},
        )
        assert response.status_code == 200, response.text

    report = measure(
        "saved_report_open",
        REPORT_TARGET_SECONDS,
        CONDITIONS_TEMPLATE.report_runs,
        _open_saved_report,
    )
    analysis = measure(
        "new_analysis",
        ANALYSIS_TARGET_SECONDS,
        CONDITIONS_TEMPLATE.analysis_runs,
        _run_new_analysis,
    )
    assistant = measure(
        "assistant_answer_with_verification",
        ASSISTANT_TARGET_SECONDS,
        CONDITIONS_TEMPLATE.assistant_runs,
        _ask_assistant,
    )
    assistant = TimingSummary(
        operation=assistant.operation,
        runs=assistant.runs,
        target_seconds=assistant.target_seconds,
        percentile_bar=90.0,
    )
    print(f"\nEVAL-RESULT nfr2 conditions={CONDITIONS_TEMPLATE}")
    for summary in (report, analysis, assistant):
        print(
            f"EVAL-RESULT nfr2 {summary.operation} runs={len(summary.runs)} "
            f"min={summary.minimum:.3f}s median={summary.median:.3f}s "
            f"p{summary.percentile_bar:.0f}={summary.percentile:.3f}s "
            f"max={summary.maximum:.3f}s target={summary.target_seconds}s "
            f"passes={summary.passes}"
        )
    assert report.passes, f"saved report max {report.maximum:.3f}s exceeds 5s"
    assert analysis.passes, f"new analysis max {analysis.maximum:.3f}s exceeds 30s"
    assert assistant.passes, f"assistant p90 {assistant.percentile:.3f}s exceeds 15s"
