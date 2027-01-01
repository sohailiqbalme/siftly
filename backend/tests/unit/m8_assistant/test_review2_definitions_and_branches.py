"""Review Round 2 (D1) — M8 definition answers and no-data/error branches (M25, M26, m-T04).

Api-level tests only: the M8 facade is exercised with MagicMock sessions and
patched loaders, exactly like the existing M8 api tests. No network, no LLM.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.contracts.auth import User
from app.contracts.peers import PeerComparison
from app.contracts.report import FindingsSection, MetricsSection
from app.modules.m3_analysis.api import AnalysisDomainError
from app.modules.m4_risk.api import RiskDomainError
from app.modules.m5_peers.api import PeerDomainError
from app.modules.m6_evidence.api import ReportDomainError
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant.domain.errors import AssistantDomainError
from tests.unit.m6_evidence.example_inputs import (
    make_finding,
    make_metric,
    make_peer_metric,
    make_report,
)

pytestmark = pytest.mark.unit

COMPANY_ID = "comp-test"
USER = User(
    id="user-test-1",
    name="Test User",
    email="user@example.com",
    role="User",
    created_at=datetime(2024, 10, 15, tzinfo=UTC),
)
UTC_NOW = datetime(2024, 10, 15, 12, 0, 0, tzinfo=UTC)
PERIOD_2023 = date(2023, 9, 30)


def _metric_2023() -> object:
    return make_metric("MET-005", Decimal("0.100000"), period_end=PERIOD_2023)


def _metric_2024() -> object:
    return make_metric("MET-005", Decimal("0.120000"))


def _comparison_with(metric_id: str) -> PeerComparison:
    return PeerComparison(
        comparison_id="comparison-test-1",
        target_company_id=COMPANY_ID,
        peer_company_ids=["comp-peer-1", "comp-peer-2", "comp-peer-3"],
        comparisons=[make_peer_metric(metric_id)],
        created_at=UTC_NOW,
    )


# --- M25: definition answers -------------------------------------------------


def test_ask_metric_definition_returns_the_formula_text() -> None:
    """M25: 'What does net margin mean?' answers with the metric's formula."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2024()]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What does net margin mean?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "Net income / Revenue" in answer.answer.answer_text
    assert "Net margin" in answer.answer.answer_text


def test_ask_rule_definition_returns_the_finding() -> None:
    """M25: a rule-only definition question is answered with its finding."""
    db = MagicMock()
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_findings", return_value=[finding]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What does RULE-001 mean?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "liquidity finding was raised" in answer.answer.answer_text


def test_ask_metric_and_rule_definition_merges_both() -> None:
    """M25: a metric + rule definition question merges the formula and the finding."""
    db = MagicMock()
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2024()]),
        patch.object(m8_api, "list_latest_findings", return_value=[finding]),
    ):
        answer = m8_api.ask_question(
            db, USER, COMPANY_ID, "What does net margin mean and what does RULE-001 mean?"
        )
    assert answer.answer.mode == "deterministic_fallback"
    assert "test formula" in answer.answer.answer_text
    assert "Net margin" in answer.answer.answer_text
    assert "liquidity finding was raised" in answer.answer.answer_text


# --- M26: metric branches ----------------------------------------------------


def test_ask_year_qualified_metric_picks_that_year() -> None:
    """M26: 'What was the net margin in 2024?' answers with the 2024 value only."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2023(), _metric_2024()]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What was the net margin in 2024?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "12.0%" in answer.answer.answer_text
    assert "30 September 2024" in answer.answer.answer_text
    assert "10.0%" not in answer.answer.answer_text


def test_ask_year_qualified_metric_with_no_match_is_not_available() -> None:
    """M26: a year filter with no result for that year says so, naming the year."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2023()]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What was the net margin in 2024?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no result for that figure has been saved for 2024" in answer.answer.answer_text


def test_ask_metric_with_no_selected_result_is_not_available() -> None:
    """M26: saved runs that hold none of the asked metrics are 'not available'."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "list_latest_metrics",
            return_value=[make_metric("MET-006", Decimal("0.200000"))],
        ),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no result for that figure has been saved" in answer.answer.answer_text


def test_ask_metric_with_a_partially_missing_metric_notes_it() -> None:
    """M26: one answered metric plus one missing metric appends the missing note."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2024()]),
    ):
        answer = m8_api.ask_question(
            db, USER, COMPANY_ID, "What is the net margin and the return on equity?"
        )
    assert answer.answer.mode == "deterministic_fallback"
    assert "12.0%" in answer.answer.answer_text
    assert "no result for one of those figures has been saved" in answer.answer.answer_text


def test_ask_metric_load_failure_other_than_not_found_is_raised() -> None:
    """M26: a non-not_found metric load failure is re-raised, not hidden."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "list_latest_metrics",
            side_effect=AnalysisDomainError("internal_error", 500),
        ),
    ):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert exc_info.value.code == "internal_error"
    assert exc_info.value.status_code == 500


# --- M26: findings branches --------------------------------------------------


def test_ask_finding_with_no_saved_run_is_not_available() -> None:
    """M26: no saved findings at all are 'not available', not an error."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "list_latest_findings",
            side_effect=RiskDomainError("not_found", 404),
        ),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Explain RULE-001.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no risk findings have been saved" in answer.answer.answer_text


def test_ask_finding_with_no_matching_rule_is_not_available() -> None:
    """M26: saved findings for other rules only are 'not available' for this rule."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_findings", return_value=[make_finding("RULE-002")]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Explain RULE-001.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no finding for that check has been saved" in answer.answer.answer_text


def test_ask_finding_load_failure_other_than_not_found_is_raised() -> None:
    """M26: a non-not_found findings load failure is re-raised, not hidden."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "list_latest_findings",
            side_effect=RiskDomainError("internal_error", 500),
        ),
    ):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.ask_question(db, USER, COMPANY_ID, "Explain RULE-001.")
    assert exc_info.value.code == "internal_error"
    assert exc_info.value.status_code == 500


# --- M26: definition branches ------------------------------------------------


def test_ask_definition_with_no_saved_metrics_is_not_available() -> None:
    """A definition is educational: catalogue answer, no saved run needed."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "list_latest_metrics",
            side_effect=AnalysisDomainError("not_found", 404),
        ),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What does net margin mean?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "Net income / Revenue" in answer.answer.answer_text
    assert answer.answer.cited_evidence


def test_ask_definition_with_no_selected_metric_is_not_available() -> None:
    """A definition needs no result for that metric; catalogue answers."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "list_latest_metrics",
            return_value=[make_metric("MET-006", Decimal("0.200000"))],
        ),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What does net margin mean?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "Net income / Revenue" in answer.answer.answer_text


def test_ask_merged_definition_without_saved_findings_still_answers_the_metric() -> None:
    """M26: a merged definition skips missing findings instead of failing."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2024()]),
        patch.object(
            m8_api,
            "list_latest_findings",
            side_effect=RiskDomainError("not_found", 404),
        ),
    ):
        answer = m8_api.ask_question(
            db, USER, COMPANY_ID, "What does net margin mean and what does RULE-001 mean?"
        )
    assert answer.answer.mode == "deterministic_fallback"
    assert "test formula" in answer.answer.answer_text


def test_ask_merged_definition_with_findings_error_is_raised() -> None:
    """M26: a non-not_found findings failure inside a definition is re-raised."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2024()]),
        patch.object(
            m8_api,
            "list_latest_findings",
            side_effect=RiskDomainError("internal_error", 500),
        ),
    ):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.ask_question(
                db,
                USER,
                COMPANY_ID,
                "What does net margin mean and what does RULE-001 mean?",
            )
    assert exc_info.value.code == "internal_error"
    assert exc_info.value.status_code == 500


# --- M26: comparison branches ------------------------------------------------


def test_ask_comparison_with_explicit_peers_skips_suggestions() -> None:
    """M26: named peers are compared directly; suggest_peers is never called."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "suggest_peers",
            side_effect=AssertionError("must not suggest peers"),
        ),
        patch.object(
            m8_api, "compare_peers", return_value=_comparison_with("MET-005")
        ) as compare_peers,
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2024()]),
    ):
        answer = m8_api.ask_question(
            db,
            USER,
            COMPANY_ID,
            "Compare the net margin with peers.",
            peer_company_ids=["comp-peer-1"],
        )
    assert answer.answer.mode == "deterministic_fallback"
    compare_peers.assert_called_once()
    assert compare_peers.call_args.args[2] == ["comp-peer-1"]


def test_ask_comparison_suggest_peers_error_is_raised() -> None:
    """M26: a suggest_peers failure is re-raised with its code and status."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "suggest_peers",
            side_effect=PeerDomainError("insufficient_data", 422),
        ),
    ):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert exc_info.value.code == "insufficient_data"
    assert exc_info.value.status_code == 422


def test_ask_comparison_with_no_suggested_peers_is_not_available() -> None:
    """M26: no suggested peers at all are 'not available', not an error."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "suggest_peers", return_value=[]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no peer companies are available for comparison" in answer.answer.answer_text


def test_ask_comparison_compare_peers_error_is_raised() -> None:
    """M26: a compare_peers failure is re-raised with its code and status."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "suggest_peers",
            return_value=[MagicMock(company_id="comp-peer-1")],
        ),
        patch.object(
            m8_api,
            "list_latest_comparison",
            side_effect=PeerDomainError("not_found", 404),
        ),
        patch.object(
            m8_api,
            "compare_peers",
            side_effect=PeerDomainError("insufficient_data", 422),
        ),
    ):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert exc_info.value.code == "insufficient_data"
    assert exc_info.value.status_code == 422


def test_ask_comparison_with_no_matching_metric_is_not_available() -> None:
    """M26: a comparison holding none of the asked metrics is 'not available'."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "suggest_peers",
            return_value=[MagicMock(company_id="comp-peer-1")],
        ),
        patch.object(
            m8_api,
            "list_latest_comparison",
            side_effect=PeerDomainError("not_found", 404),
        ),
        patch.object(m8_api, "compare_peers", return_value=_comparison_with("MET-006")),
        patch.object(m8_api, "list_latest_metrics", return_value=[_metric_2024()]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no peer comparison is available" in answer.answer.answer_text


def test_ask_comparison_with_no_saved_target_metrics_is_not_available() -> None:
    """M26: a comparison with no saved target metrics is 'not available'."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(
            m8_api,
            "suggest_peers",
            return_value=[MagicMock(company_id="comp-peer-1")],
        ),
        patch.object(
            m8_api,
            "list_latest_comparison",
            side_effect=PeerDomainError("not_found", 404),
        ),
        patch.object(m8_api, "compare_peers", return_value=_comparison_with("MET-005")),
        patch.object(
            m8_api,
            "list_latest_metrics",
            side_effect=AnalysisDomainError("not_found", 404),
        ),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no metric results have been saved" in answer.answer.answer_text


# --- M26: summary branches ---------------------------------------------------


def test_ask_summary_report_error_is_raised() -> None:
    """M26: a report-build failure inside a summary is re-raised."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "build_report", side_effect=ReportDomainError("internal_error", 500)),
    ):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.ask_question(db, USER, COMPANY_ID, "Summarise the analysis.")
    assert exc_info.value.code == "internal_error"
    assert exc_info.value.status_code == 500


def test_ask_summary_with_no_available_sections_is_not_available() -> None:
    """M26: a report with empty metric and finding sections is 'not available'."""
    db = MagicMock()
    empty_report = make_report().model_copy(
        update={
            "metrics": MetricsSection(status="not_available", reason="no figures here"),
            "findings": FindingsSection(status="not_available", reason="no findings here"),
        }
    )
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(m8_api, "validate_company_has_data", return_value=None),
        patch.object(m8_api, "build_report", return_value=empty_report),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Summarise the analysis.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no figures are available for this company" in answer.answer.answer_text


# --- m-T04: peer validation ---------------------------------------------------


def test_ask_with_self_as_peer_is_422() -> None:
    """m-T04: naming the target company itself as a peer is rejected."""
    db = MagicMock()
    with pytest.raises(AssistantDomainError) as exc_info:
        m8_api.ask_question(
            db,
            USER,
            COMPANY_ID,
            "Compare the net margin with peers.",
            peer_company_ids=[COMPANY_ID],
        )
    assert exc_info.value.code == "validation_error"
    assert exc_info.value.status_code == 422


def test_ask_with_duplicate_peer_ids_is_422() -> None:
    """m-T04: repeating a peer id is rejected."""
    db = MagicMock()
    with pytest.raises(AssistantDomainError) as exc_info:
        m8_api.ask_question(
            db,
            USER,
            COMPANY_ID,
            "Compare the net margin with peers.",
            peer_company_ids=["comp-peer-1", "comp-peer-1"],
        )
    assert exc_info.value.code == "validation_error"
    assert exc_info.value.status_code == 422
