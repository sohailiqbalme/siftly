# m10_evaluation — NFR-4 reliability and error handling measurement (R-04).
#
# The fault set in `fault_cases.py` is run here: every runnable case
# must show a clear message or the fixed fallback, and none may save a
# half-finished or unchecked analysis. The three BLOCKED cases (backup
# restore, rollback, staging) are asserted to carry their reason and
# owner — they are reported in the evaluation report, not claimed.

from datetime import UTC, date, datetime

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.contracts.assistant import ExplanationStatement
from app.core.http_client import get_with_retry
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError
from app.modules.m2_validation.api import list_valid_statements, validate_company
from app.modules.m2_validation.models import (
    CompanyRow,
    FinancialStatementRow,
    InstrumentRow,
)
from app.modules.m3_analysis.api import (
    AnalysisDomainError,
    calculate_and_persist_metrics,
    list_latest_metrics,
)
from app.modules.m7_explain_verify.api import verify_statements
from app.modules.m8_assistant.api import (
    ask_question,
    get_history_entry,
    list_history,
)
from tests.evaluation.evaluation_env import EvaluationEnv
from tests.evaluation.fault_cases import FAULT_CASES

pytestmark = [pytest.mark.evaluation, pytest.mark.integration]

TEST_USER_AGENT = "FYP-F-23-020 evaluation-test@example.com"


def _metric_row_count(db: Session, company_id: str) -> int:
    """Rows saved for a company in the metric_results table (raw count)."""
    return int(
        db.execute(
            text("SELECT COUNT(*) FROM metric_results WHERE company_id = :cid"),
            {"cid": company_id},
        ).scalar_one()
    )


def test_nfr4_fault_set_shows_clear_messages_and_saves_nothing_half_finished(
    eval_env: EvaluationEnv,
) -> None:
    """NFR-4: 100% of the runnable fault cases fail closed (7/7)."""
    results: list[tuple[str, str]] = []

    # F01: provider down (connection refused).
    attempts = 0

    def _refused(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("connection refused", request=request)

    with httpx.Client(transport=httpx.MockTransport(_refused)) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT, http_client=http_client, sleep_fn=lambda _s: None
        )
        with pytest.raises(AcquisitionDomainError) as exc_info:
            client.fetch_company_directory()
    assert exc_info.value.code == "provider_unavailable"
    assert exc_info.value.status_code == 503
    assert attempts == 3
    results.append(("F01", "provider_unavailable 503 after 3 attempts"))

    # F02: provider returns 500 on every attempt.
    attempts = 0

    def _server_error(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(500, json={"error": "boom"})

    with httpx.Client(transport=httpx.MockTransport(_server_error)) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT, http_client=http_client, sleep_fn=lambda _s: None
        )
        with pytest.raises(AcquisitionDomainError) as exc_info:
            client.fetch_company_directory()
    assert exc_info.value.code == "provider_unavailable"
    assert exc_info.value.status_code == 503
    assert attempts == 3
    results.append(("F02", "provider_unavailable 503 after 3 attempts"))

    # F06: provider fails twice, then succeeds — the retry with a pause works.
    attempts = 0

    def _flaky(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(500, json={"error": "boom"})
        return httpx.Response(200, json={"ok": True})

    with httpx.Client(transport=httpx.MockTransport(_flaky)) as http_client:
        response = get_with_retry(http_client, "https://example.invalid/", backoff_seconds=0.01)
    assert response.status_code == 200
    assert attempts == 3
    results.append(("F06", "200 after 3 attempts"))

    with eval_env.session_factory() as db:
        # F03: invalid data — a company whose only statement is invalid.
        bad_company_id = "sec:0000000099"
        db.add(
            CompanyRow(
                id=bad_company_id,
                name="Test Invalid",
                sector="Technology",
                market_code="US",
                fiscal_year_end_month=9,
                external_ids={},
            )
        )
        db.add(
            InstrumentRow(
                id=f"{bad_company_id}:instr",
                company_id=bad_company_id,
                ticker="TESTBAD",
                exchange_mic="XNAS",
                currency="USD",
            )
        )
        db.add(
            FinancialStatementRow(
                id=f"{bad_company_id}:2024-09-30",
                company_id=bad_company_id,
                filing_type="10-K",
                period_end=date(2024, 9, 30),
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference="accn-bad-2024",
                filed_at=datetime(2024, 10, 15, tzinfo=UTC),
                items={"revenue": "-50", "net_income": "150"},
            )
        )
        db.commit()
        report = validate_company(db, bad_company_id, reference_date=date(2025, 3, 1))
        assert report.passed is False
        assert list_valid_statements(db, bad_company_id) == []
        _snapshot_id, metric_results = calculate_and_persist_metrics(db, bad_company_id)
        assert all(result.status != "computed" for result in metric_results)
        results.append(("F03", "validation failed; no metric computed from invalid data"))

        # F05: unknown company analysed.
        with pytest.raises(AnalysisDomainError) as exc_info_m3:
            calculate_and_persist_metrics(db, "sec:no-such-company")
        assert exc_info_m3.value.code == "not_found"
        assert _metric_row_count(db, "sec:no-such-company") == 0
        results.append(("F05", "not_found 404; no rows saved"))

        # F04: an answer that fails verification falls back, never unchecked.
        aapl_id = eval_env.company_id("aapl")
        evidence = next(
            item
            for item in list_latest_metrics(db, aapl_id)
            if item.metric_id == "MET-005"
            and item.period_end == max(r.period_end for r in list_latest_metrics(db, aapl_id))
        ).evidence
        verified = verify_statements(
            [
                ExplanationStatement(
                    kind="number",
                    text="The recorded value is 999999.",
                    value="999999",
                    evidence_index=0,
                )
            ],
            [evidence],
            None,
        )
        assert verified.mode == "deterministic_fallback"
        assert "999999" not in verified.answer_text
        results.append(("F04", "tampered answer fell back; tampered value not shown"))

        # F04 (continued): only checked answers are ever saved to history.
        asked = ask_question(db, eval_env.user, aapl_id, "What is the net margin of AAPL in 2024?")
        saved = get_history_entry(db, eval_env.user, asked.history_id)
        assert saved.answer.mode == "deterministic_fallback"
        results.append(("F04-history", "saved history entry is a checked answer"))

        # F07: a question for a company with no data at all.
        empty_company_id = "sec:0000000098"
        db.add(
            CompanyRow(
                id=empty_company_id,
                name="Test Empty",
                sector="Technology",
                market_code="US",
                fiscal_year_end_month=9,
                external_ids={},
            )
        )
        db.commit()
        before = len(list_history(db, eval_env.user))
        # A known company with no validated statements gets a
        # prerequisite answer (not a bare 422), saved like any answer.
        answer = ask_question(db, eval_env.user, empty_company_id, "What is the net margin?")
        assert "no validated statements" in answer.answer.answer_text
        assert len(list_history(db, eval_env.user)) == before + 1
        results.append(("F07", "prerequisite answer; history entry saved"))

    runnable = [case for case in FAULT_CASES if case.status == "runnable"]
    covered = {case_id.split("-")[0] for case_id, _ in results}
    assert (
        covered
        == {case.case_id for case in runnable}
        == {
            "F01",
            "F02",
            "F03",
            "F04",
            "F05",
            "F06",
            "F07",
        }
    )
    print(f"\nEVAL-RESULT nfr4 runnable={len(runnable)} passed={len(covered)} results={results}")


def test_nfr4_blocked_cases_carry_a_reason_and_an_owner() -> None:
    """NFR-4: every BLOCKED fault case names its reason and its owner."""
    blocked = [case for case in FAULT_CASES if case.status == "blocked"]
    assert {case.case_id for case in blocked} == {"F08", "F09", "F10"}
    for case in blocked:
        assert case.blocked_reason.strip(), case.case_id
        assert case.owner.strip(), case.case_id
    print(
        "\nEVAL-RESULT nfr4_blocked="
        + ", ".join(f"{case.case_id}:{case.owner}" for case in blocked)
    )
