# m10_evaluation — the seeded environment really works end to end (R-01, R-02, R-03).
#
# The harness is only worth trusting if the seed it stands on is real:
# every seeded company validates, calculates, evaluates, compares and
# reports through the production code paths.

import pytest

from app.modules.m3_analysis.api import list_latest_metrics
from app.modules.m4_risk.api import list_latest_findings
from app.modules.m5_peers.api import compare_peers
from app.modules.m6_evidence.api import list_latest_report
from tests.evaluation.evaluation_env import EvaluationEnv, eval_env  # noqa: F401
from tests.evaluation.golden_seeding import QUESTION_COMPANIES

pytestmark = [pytest.mark.evaluation, pytest.mark.integration]


def test_every_seeded_company_validates_calculates_and_reports(
    eval_env: EvaluationEnv,
) -> None:
    """Each seeded company has stored metrics, findings and a report."""
    with eval_env.session_factory() as db:
        for ticker in QUESTION_COMPANIES:
            company_id = eval_env.company_id(ticker)
            metrics = list_latest_metrics(db, company_id)
            assert metrics, f"{ticker} has no stored metrics"
            assert any(r.status == "computed" for r in metrics), ticker
            findings = list_latest_findings(db, company_id)
            assert findings, f"{ticker} has no stored findings"
            report = list_latest_report(db, company_id)
            assert report.metrics.status == "available", ticker


def test_technology_companies_compare_with_three_peers(eval_env: EvaluationEnv) -> None:
    """AAPL compares against MSFT, NVDA and GOOGL (M5 needs 3 peers)."""
    with eval_env.session_factory() as db:
        comparison = compare_peers(
            db,
            eval_env.company_id("aapl"),
            [
                eval_env.company_id("msft"),
                eval_env.company_id("nvda"),
                eval_env.company_id("googl"),
            ],
        )
        assert len(comparison.comparisons) == 26
