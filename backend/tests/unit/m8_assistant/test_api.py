"""Unit tests for the M8 API facade (FR-12, FR-13, FR-17, FR-19.9, FR-22, M8-07, M8-08)."""

from contextlib import ExitStack
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.contracts.assistant import VerifiedExplanation
from app.contracts.auth import User
from app.contracts.canonical import Company, FinancialStatement
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
from app.modules.m3_analysis.api import AnalysisDomainError
from app.modules.m5_peers.api import PeerDomainError
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m7_explain_verify.api import ExplainDomainError
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant import repository as m8_repository
from app.modules.m8_assistant.domain.errors import AssistantDomainError
from tests.unit.m6_evidence.example_inputs import (
    make_evidence,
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


def _declined_guard() -> VerifiedExplanation:
    """An out-of-scope guard result (M7's decline text)."""
    return VerifiedExplanation(
        answer_text=(
            "I can't answer that. I can explain the figures and findings in "
            "this company's analysis, using only the verified evidence. I don't "
            "give buy, sell or hold advice, price predictions, or personal advice."
        ),
        mode="scope_declined",
        generated_at=UTC_NOW,
    )


def _scope_passing() -> ExitStack:
    """Patch the scope seam so the question passes the guard (M03)."""
    stack = ExitStack()
    stack.enter_context(patch.object(m8_api, "check_question_scope", return_value=None))
    stack.enter_context(patch.object(m8_api, "validate_company_has_data", return_value=None))
    return stack


def _scope_declined() -> ExitStack:
    """Patch the scope seam so the question is declined before any load (M03)."""
    stack = ExitStack()
    stack.enter_context(
        patch.object(m8_api, "check_question_scope", return_value=_declined_guard())
    )
    stack.enter_context(
        patch.object(
            m8_api,
            "validate_company_has_data",
            side_effect=AssertionError("must not validate when declined"),
        )
    )
    return stack


def _peer_company(company_id: str) -> Company:
    """One synthetic TEST peer company."""
    return Company(
        company_id=company_id,
        name=f"Test {company_id}",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=9,
        external_ids={"ticker": f"TEST{company_id[-1]}"},
    )


def test_ask_metric_question_returns_cited_answer_and_saves_history() -> None:
    """A metric question is answered with its metric, period, formula and source (M8-02)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "12.0%" in answer.answer.answer_text
    assert "Net margin" in answer.answer.answer_text
    assert "30 September 2024" in answer.answer.answer_text
    assert "test formula" in answer.answer.answer_text
    assert "SEC EDGAR" in answer.answer.answer_text
    assert answer.answer.notice_key == "app.educationalNotice"
    assert answer.history_id
    assert answer.input_method == "typed"
    assert answer.speak_text is None


def test_ask_out_of_scope_question_is_declined_without_loading() -> None:
    """An advice question is declined before any figure is loaded (M8-03)."""
    db = MagicMock()
    with (
        _scope_declined(),
        patch.object(m8_api, "list_latest_metrics", side_effect=AssertionError("must not load")),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Should I buy this company?")
    assert answer.answer.mode == "scope_declined"
    assert "buy, sell or hold advice" in answer.answer.answer_text
    assert answer.answer.cited_evidence == []


def test_ask_urdu_question_returns_urdu_answer_with_unchanged_numbers() -> None:
    """A Urdu answer carries Urdu text with unchanged numbers and sources (FR-17)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?", language="ur")
    assert answer.answer.mode == "deterministic_fallback"
    assert answer.answer.language == "ur"
    assert "برائے" in answer.answer.answer_text
    assert "12.0%" in answer.answer.answer_text
    assert "SEC EDGAR" in answer.answer.answer_text


def test_ask_urdu_decline_uses_the_drafted_urdu_text() -> None:
    """An out-of-scope Urdu question is declined in Urdu (M8-03, M8-06)."""
    db = MagicMock()
    with _scope_declined():
        answer = m8_api.ask_question(
            db, USER, COMPANY_ID, "Should I buy this company?", language="ur"
        )
    assert answer.answer.mode == "scope_declined"
    assert answer.answer.language == "ur"
    assert "خرید" in answer.answer.answer_text


def test_ask_unknown_company_is_404() -> None:
    """An unknown company returns 404, not a guessed answer (M8-08)."""
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(
            m8_api,
            "validate_company_has_data",
            side_effect=ExplainDomainError("not_found", 404),
        ),
    ):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.ask_question(db, USER, "no-such-company", "What is the net margin?")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_ask_company_with_no_validated_data_answers_prerequisite() -> None:
    """No validated statements: an answer naming the prerequisite.

    Black-box QA: a bare 422 `insufficient_data` is not an assistant
    answer. The known-company value question states what is missing;
    an unknown company stays 404 (test above).
    """
    db = MagicMock()
    with (
        patch.object(m8_api, "check_question_scope", return_value=None),
        patch.object(
            m8_api,
            "validate_company_has_data",
            side_effect=ExplainDomainError("insufficient_data", 422),
        ),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert "no validated statements" in answer.answer.answer_text


def test_ask_metric_with_no_saved_run_is_not_available() -> None:
    """Validated data but no saved metric run is 'not available', not an error (M8-08)."""
    db = MagicMock()
    with (
        _scope_passing(),
        patch.object(
            m8_api,
            "list_latest_metrics",
            side_effect=AnalysisDomainError("not_found", 404),
        ),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "no metric results have been saved" in answer.answer.answer_text


def test_ask_unmatched_question_is_not_available() -> None:
    """A question matching nothing is 'not available' with a reason (M8-01)."""
    db = MagicMock()
    with _scope_passing():
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Tell me a joke.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "can't answer that question" in answer.answer.answer_text


def test_ask_with_an_invalid_language_is_422() -> None:
    """An unsupported language is rejected before any load (M8-06, M8-08)."""
    db = MagicMock()
    with pytest.raises(AssistantDomainError) as exc_info:
        m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?", language="fr")
    assert exc_info.value.code == "validation_error"
    assert exc_info.value.status_code == 422


def test_ask_with_an_empty_question_is_422() -> None:
    """A blank question is rejected before any load (M8-08)."""
    db = MagicMock()
    with pytest.raises(AssistantDomainError) as exc_info:
        m8_api.ask_question(db, USER, COMPANY_ID, "   ")
    assert exc_info.value.code == "validation_error"


def test_ask_finding_question_returns_the_finding() -> None:
    """A finding question is answered from the latest findings (M8-02)."""
    db = MagicMock()
    finding = make_finding("RULE-001", triggered=True, result="0.500000")
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_findings", return_value=[finding]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Explain RULE-001.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "liquidity finding was raised" in answer.answer.answer_text


def test_ask_comparison_uses_suggested_peers() -> None:
    """A bare comparison question compares with the first suggested peers (M8-02)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    comparison = PeerComparison(
        comparison_id="comparison-test-1",
        target_company_id=COMPANY_ID,
        peer_company_ids=["comp-peer-1", "comp-peer-2", "comp-peer-3"],
        comparisons=[make_peer_metric("MET-005")],
        created_at=UTC_NOW,
    )
    with (
        _scope_passing(),
        patch.object(
            m8_api,
            "suggest_peers",
            return_value=[_peer_company(f"comp-peer-{n}") for n in (1, 2, 3, 4)],
        ),
        patch.object(
            m8_api,
            "list_latest_comparison",
            side_effect=PeerDomainError("not_found", 404),
        ),
        patch.object(m8_api, "compare_peers", return_value=comparison),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "12.0%" in answer.answer.answer_text
    assert "10.0%" in answer.answer.answer_text


def test_ask_summary_question_covers_metrics_and_findings() -> None:
    """A summary question answers from the whole report (M8-02)."""
    db = MagicMock()
    report = make_report()
    with (
        _scope_passing(),
        patch.object(m8_api, "build_report", return_value=report),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Summarise the analysis.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "plain summary of the latest figures" in answer.answer.answer_text
    assert "Net margin was 12.0%." in answer.answer.answer_text
    assert "Risk checks." in answer.answer.answer_text
    assert "MET-005" not in answer.answer.answer_text
    assert "RULE-001" not in answer.answer.answer_text


def test_ask_with_speak_answer_marks_the_verified_text_for_speech() -> None:
    """A typed ask with speech requested marks the same verified text (M8-05)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(
            db, USER, COMPANY_ID, "What is the net margin?", speak_answer=True
        )
    assert answer.speak_text == answer.answer.answer_text


def test_list_history_clamps_the_limit() -> None:
    """A history list over the maximum is clamped, not rejected (M8-04)."""
    db = MagicMock()
    with patch.object(m8_repository, "list_entries", return_value=[]) as list_entries:
        assert m8_api.list_history(db, USER, limit=500) == []
    _, kwargs = list_entries.call_args
    assert kwargs["limit"] == 100


def test_get_history_entry_unknown_is_404() -> None:
    """A missing history entry returns 404 (M8-04)."""
    db = MagicMock()
    with patch.object(m8_repository, "get_entry", return_value=None):
        with pytest.raises(AssistantDomainError) as exc_info:
            m8_api.get_history_entry(db, USER, "no-such-entry")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_scope_check_uses_the_direct_guard() -> None:
    """The scope check calls the keyword guard, not the report builder (M03)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    with (
        patch.object(m8_api, "check_question_scope", return_value=None) as scope,
        patch.object(m8_api, "validate_company_has_data", return_value=None) as validate,
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert answer.answer.mode == "deterministic_fallback"
    scope.assert_called_once_with("What is the net margin?")
    validate.assert_called_once_with(db, COMPANY_ID)


def _statement(*, period_type: str, items: dict[str, Decimal]) -> FinancialStatement:
    """One synthetic TEST statement for period-type recovery (M01)."""
    return FinancialStatement(
        statement_id=f"stmt-{period_type}",
        company_id=COMPANY_ID,
        filing_type="10-K" if period_type == "annual" else "10-Q",
        period_end=date(2024, 12, 31),
        period_type=period_type,  # type: ignore[arg-type]
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=f"accn-{period_type}",
        filed_at=datetime(2025, 1, 15, tzinfo=UTC),
        items=items,
    )


def _typed_metric(*, value: Decimal, items: dict[str, Decimal]) -> MetricResult:
    """One synthetic TEST metric result whose Evidence inputs match `items` (M01)."""
    metric = make_metric("MET-005", value, period_end=date(2024, 12, 31))
    evidence = make_evidence(
        result=str(value),
        inputs={f"current.{key}": str(item) for key, item in items.items()},
    )
    return metric.model_copy(update={"evidence": evidence})


def test_metric_answer_prefers_the_annual_figure_on_a_shared_period_end() -> None:
    """Annual and quarterly results sharing a date answer the annual figure (M01)."""
    db = MagicMock()
    annual_items = {"revenue": Decimal("1200"), "net_income": Decimal("120")}
    quarterly_items = {"revenue": Decimal("300"), "net_income": Decimal("30")}
    annual = _typed_metric(value=Decimal("0.120000"), items=annual_items)
    quarterly = _typed_metric(value=Decimal("0.030000"), items=quarterly_items)
    statements = [
        _statement(period_type="annual", items=annual_items),
        _statement(period_type="quarterly", items=quarterly_items),
    ]
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_metrics", return_value=[quarterly, annual]),
        patch.object(m7_api, "list_valid_statements", return_value=statements),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert "12.0%" in answer.answer.answer_text
    assert "3.0%" not in answer.answer.answer_text


def test_metric_answer_without_a_period_tie_loads_no_statements() -> None:
    """A single result per metric answers without the statement load (M01)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
        patch.object(m8_api, "result_period_types", side_effect=AssertionError("must not load")),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert "12.0%" in answer.answer.answer_text


def test_select_results_prefers_annual_on_a_shared_period_end() -> None:
    """_select_results resolves an annual/quarterly tie to the annual figure (M01)."""
    annual_items = {"revenue": Decimal("1200"), "net_income": Decimal("120")}
    quarterly_items = {"revenue": Decimal("300"), "net_income": Decimal("30")}
    annual = _typed_metric(value=Decimal("0.120000"), items=annual_items)
    quarterly = _typed_metric(value=Decimal("0.030000"), items=quarterly_items)
    period_types: dict[int, str | None] = {id(quarterly): "quarterly", id(annual): "annual"}
    selected, missing = m8_api._select_results(
        [quarterly, annual], ("MET-005",), None, period_types
    )
    assert selected == [annual]
    assert missing == []
    # Without typing the first result at the latest date wins, as before.
    selected, _ = m8_api._select_results([quarterly, annual], ("MET-005",), None)
    assert selected == [quarterly]


def test_metric_answer_with_a_missing_metric_notes_it_in_the_verified_answer() -> None:
    """A partially missing metric set notes the gap inside the verified draft (m-P28)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    with (
        _scope_passing(),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin and ROE?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "12.0%" in answer.answer.answer_text
    assert "no result for one of those figures has been saved" in answer.answer.answer_text
    assert any(
        check.supported and "no result for one of those figures has been saved" in check.claim_text
        for check in answer.answer.claims
    )


def _persisted_comparison(peer_ids: list[str]) -> PeerComparison:
    """One synthetic TEST persisted comparison for the given peers (M44)."""
    return PeerComparison(
        comparison_id="comparison-test-1",
        target_company_id=COMPANY_ID,
        peer_company_ids=peer_ids,
        comparisons=[make_peer_metric("MET-005")],
        created_at=UTC_NOW,
    )


def _suggested_peers() -> list[Company]:
    """The first suggested peers for a bare comparison question (M44)."""
    return [_peer_company(f"comp-peer-{n}") for n in (1, 2, 3, 4)]


def test_ask_comparison_reuses_the_latest_persisted_comparison() -> None:
    """A bare comparison reuses a persisted run for the same peers (M44)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    persisted = _persisted_comparison(["comp-peer-1", "comp-peer-2", "comp-peer-3"])
    with (
        _scope_passing(),
        patch.object(m8_api, "suggest_peers", return_value=_suggested_peers()),
        patch.object(m8_api, "list_latest_comparison", return_value=persisted),
        patch.object(m8_api, "compare_peers", side_effect=AssertionError("must not recompute")),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "12.0%" in answer.answer.answer_text
    assert "10.0%" in answer.answer.answer_text


def test_ask_comparison_recomputes_when_no_run_is_persisted() -> None:
    """No persisted comparison means a fresh comparison (M44)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    comparison = _persisted_comparison(["comp-peer-1", "comp-peer-2", "comp-peer-3"])
    with (
        _scope_passing(),
        patch.object(m8_api, "suggest_peers", return_value=_suggested_peers()),
        patch.object(
            m8_api,
            "list_latest_comparison",
            side_effect=PeerDomainError("not_found", 404),
        ),
        patch.object(m8_api, "compare_peers", return_value=comparison),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "10.0%" in answer.answer.answer_text


def test_ask_comparison_recomputes_when_the_persisted_run_covers_other_peers() -> None:
    """A persisted run for different peers is not reused (M44)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    persisted = _persisted_comparison(["comp-other-1", "comp-other-2", "comp-other-3"])
    fresh = _persisted_comparison(["comp-peer-1", "comp-peer-2", "comp-peer-3"])
    with (
        _scope_passing(),
        patch.object(m8_api, "suggest_peers", return_value=_suggested_peers()),
        patch.object(m8_api, "list_latest_comparison", return_value=persisted),
        patch.object(m8_api, "compare_peers", return_value=fresh) as recompute,
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "Compare the net margin with peers.")
    assert answer.answer.mode == "deterministic_fallback"
    assert "10.0%" in answer.answer.answer_text
    recompute.assert_called_once()


def test_ask_comparison_with_named_peers_always_compares_fresh() -> None:
    """Named peers compare fresh, never reuse a persisted run (M44)."""
    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    fresh = _persisted_comparison(["comp-peer-1"])
    with (
        _scope_passing(),
        patch.object(
            m8_api,
            "list_latest_comparison",
            side_effect=AssertionError("must not read a persisted run"),
        ),
        patch.object(m8_api, "compare_peers", return_value=fresh),
        patch.object(m8_api, "list_latest_metrics", return_value=[metric]),
    ):
        answer = m8_api.ask_question(
            db,
            USER,
            COMPANY_ID,
            "Compare the net margin with peers.",
            peer_company_ids=["comp-peer-1"],
        )
    assert answer.answer.mode == "deterministic_fallback"
    assert "10.0%" in answer.answer.answer_text


def test_ask_uses_gemini_and_fails_over_to_groq_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When LLM keys exist, M8 calls Gemini -> Groq failover and verifies the reply."""
    import json

    import httpx

    from app.modules.m7_explain_verify import api as m7_module
    from app.modules.m7_explain_verify.adapters.failover_llm_adapter import FailoverLlmAdapter
    from app.modules.m7_explain_verify.adapters.gemini_llm_adapter import GeminiLlmAdapter
    from app.modules.m7_explain_verify.adapters.groq_llm_adapter import GroqLlmAdapter
    from app.modules.m7_explain_verify.adapters.provider_config import load_llm_settings

    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    llm = load_llm_settings()
    calls: list[str] = []

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        calls.append("gemini")
        return httpx.Response(503, json={"error": "high demand"})

    def groq_handler(request: httpx.Request) -> httpx.Response:
        calls.append("groq")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "statements": [
                                        {
                                            "kind": "number",
                                            "text": (
                                                "Net margin for 2024-09-30 is 12.0% "
                                                "(source: SEC_EDGAR)."
                                            ),
                                            "value": "0.120000",
                                            "evidence_index": 0,
                                        },
                                        {
                                            "kind": "plain",
                                            "text": (
                                                "It measures net profit earned per dollar "
                                                "of revenue."
                                            ),
                                        },
                                    ]
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 120, "completion_tokens": 40},
                "model": "openai/gpt-oss-120b",
            },
        )

    adapter = FailoverLlmAdapter(
        [
            GeminiLlmAdapter(
                llm,
                "test-gemini-key",
                http_client=httpx.Client(transport=httpx.MockTransport(gemini_handler)),
            ),
            GroqLlmAdapter(
                llm,
                "test-groq-key",
                http_client=httpx.Client(transport=httpx.MockTransport(groq_handler)),
            ),
        ],
        llm,
    )
    monkeypatch.setattr(m7_module, "build_default_llm_adapter", lambda: adapter)
    monkeypatch.setattr(m7_module, "_statement_context_by_period", lambda _db, _cid: {})
    with _scope_passing(), patch.object(m8_api, "list_latest_metrics", return_value=[metric]):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert calls == ["gemini", "groq"]
    assert answer.answer.mode == "llm_verified"
    assert "It measures net profit earned per dollar of revenue." in answer.answer.answer_text
    assert "12.0%" in answer.answer.answer_text
    assert answer.answer.cited_evidence == [metric.evidence]


def test_ask_unmatched_open_question_uses_llm_over_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Open-ended questions not matching keywords use Gemini/Groq over the report."""
    import json

    import httpx

    from app.modules.m7_explain_verify import api as m7_module
    from app.modules.m7_explain_verify.adapters.gemini_llm_adapter import GeminiLlmAdapter
    from app.modules.m7_explain_verify.adapters.provider_config import load_llm_settings

    db = MagicMock()
    report = make_report()
    llm = load_llm_settings()

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "statements": [
                                                {
                                                    "kind": "number",
                                                    "text": "Net margin for 2024-09-30 was 12.0%.",
                                                    "value": "0.120000",
                                                    "evidence_index": 0,
                                                },
                                                {
                                                    "kind": "plain",
                                                    "text": (
                                                        "Profitability reflects verified "
                                                        "SEC_EDGAR figures."
                                                    ),
                                                },
                                            ]
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 25},
                "modelVersion": "gemini-3.5-flash-lite",
            },
        )

    adapter = GeminiLlmAdapter(
        llm,
        "test-gemini-key",
        http_client=httpx.Client(transport=httpx.MockTransport(gemini_handler)),
    )
    monkeypatch.setattr(m7_module, "build_default_llm_adapter", lambda: adapter)
    monkeypatch.setattr(m7_module, "_statement_context_by_period", lambda _db, _cid: {})
    with (
        _scope_passing(),
        patch.object(m8_api, "build_report", return_value=report),
        patch.object(m8_api, "result_period_types", return_value={}),
    ):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "How is profitability looking?")
    assert answer.answer.mode == "llm_verified"
    assert "Profitability reflects verified SEC_EDGAR figures." in answer.answer.answer_text
    assert "12.0%" in answer.answer.answer_text


def test_ask_falls_back_to_deterministic_when_llm_fails_or_tampers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When providers fail or tamper a number, M8 returns the verified deterministic draft."""
    import json

    import httpx

    from app.modules.m7_explain_verify import api as m7_module
    from app.modules.m7_explain_verify.adapters.gemini_llm_adapter import GeminiLlmAdapter
    from app.modules.m7_explain_verify.adapters.provider_config import load_llm_settings

    db = MagicMock()
    metric = make_metric("MET-005", Decimal("0.120000"))
    llm = load_llm_settings()

    tampered_adapter = GeminiLlmAdapter(
        llm,
        "test-gemini-key",
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(
                    200,
                    json={
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": json.dumps(
                                                {
                                                    "statements": [
                                                        {
                                                            "kind": "number",
                                                            "text": "Net margin is 99.9%.",
                                                            "value": "0.999000",
                                                            "evidence_index": 0,
                                                        }
                                                    ]
                                                }
                                            )
                                        }
                                    ]
                                }
                            }
                        ]
                    },
                )
            )
        ),
    )
    monkeypatch.setattr(m7_module, "build_default_llm_adapter", lambda: tampered_adapter)
    monkeypatch.setattr(m7_module, "_statement_context_by_period", lambda _db, _cid: {})
    with _scope_passing(), patch.object(m8_api, "list_latest_metrics", return_value=[metric]):
        answer = m8_api.ask_question(db, USER, COMPANY_ID, "What is the net margin?")
    assert answer.answer.mode == "deterministic_fallback"
    assert "99.9%" not in answer.answer.answer_text
    assert "12.0%" in answer.answer.answer_text
    assert answer.answer.cited_evidence == [metric.evidence]
