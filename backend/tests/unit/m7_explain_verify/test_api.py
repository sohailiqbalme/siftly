"""Unit tests for the M7 API facade (FR-11, FR-13, FR-22, M7-06, M7-08)."""

from contextlib import AbstractContextManager
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.contracts.assistant import ExplanationStatement
from app.modules.m2_validation.api import ValidationDomainError
from app.modules.m4_risk.api import RiskDomainError
from app.modules.m6_evidence.api import ReportDomainError
from app.modules.m7_explain_verify import api as m7_api
from app.modules.m7_explain_verify.adapters.fake_llm_adapter import FakeLlmAdapter
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmDraft, LlmPrompt
from app.modules.m7_explain_verify.domain.errors import ExplainDomainError
from tests.unit.m6_evidence.example_inputs import (
    make_evidence,
    make_finding,
    make_metric,
    make_report,
)

pytestmark = pytest.mark.unit

COMPANY_ID = "comp-test"


def _patched_company(db: MagicMock) -> list[AbstractContextManager[object]]:
    """Patch the company + validated-statements checks to succeed."""
    return [
        patch.object(m7_api, "get_company", return_value=MagicMock()),
        patch.object(m7_api, "list_valid_statements", return_value=["stmt"]),
    ]


def test_explain_finding_happy_path_is_verified() -> None:
    """A finding explanation verifies and shows the finding (M7-06)."""
    db = MagicMock()
    finding = make_finding("RULE-001", triggered=True)
    patches = _patched_company(db)
    patches.append(patch.object(m7_api, "list_latest_findings", return_value=[finding]))
    with patches[0], patches[1], patches[2]:
        # No provider keys in tests: inject the fake explicitly, since
        # the default path is now the honest deterministic fallback.
        explanation = m7_api.explain_finding(db, COMPANY_ID, "RULE-001", adapter=FakeLlmAdapter())
    assert explanation.mode == "llm_verified"
    assert "Test check" in explanation.answer_text
    assert "RULE-001" not in explanation.answer_text
    assert explanation.cited_evidence == [finding.evidence]
    assert explanation.notice_key == "app.educationalNotice"
    assert all(check.supported for check in explanation.claims)


def test_explain_finding_tampered_draft_falls_back() -> None:
    """A tampered number in the draft switches the answer to fallback (M7-03)."""
    db = MagicMock()
    finding = make_finding("RULE-001", triggered=True)
    tampered = FakeLlmAdapter(
        draft_override=LlmDraft(
            statements=[
                ExplanationStatement(
                    kind="number",
                    text="The result is 99.",
                    value="99",
                    evidence_index=0,
                )
            ]
        )
    )
    patches = _patched_company(db)
    patches.append(patch.object(m7_api, "list_latest_findings", return_value=[finding]))
    with patches[0], patches[1], patches[2]:
        explanation = m7_api.explain_finding(db, COMPANY_ID, "RULE-001", adapter=tampered)
    assert explanation.mode == "deterministic_fallback"
    assert "99" not in explanation.answer_text
    assert "liquidity finding was raised" in explanation.answer_text
    assert "RULE-001" not in explanation.answer_text
    assert explanation.claims[0].supported is False


def test_explain_finding_scope_decline_needs_no_database() -> None:
    """An out-of-scope question is declined before any load (M7-04, M7-08)."""
    db = MagicMock()
    with patch.object(m7_api, "get_company", side_effect=AssertionError("must not load")):
        explanation = m7_api.explain_finding(
            db, COMPANY_ID, "RULE-001", question="Should I buy this company?"
        )
    assert explanation.mode == "scope_declined"
    assert "buy, sell or hold advice" in explanation.answer_text
    assert explanation.cited_evidence == []


def test_check_question_scope_needs_no_database_or_report() -> None:
    """The direct scope guard decides with no load and no LLM call (M03)."""
    assert m7_api.check_question_scope("What is the net margin?") is None
    assert m7_api.check_question_scope(None) is None
    declined = m7_api.check_question_scope("Should I buy this company?")
    assert declined is not None
    assert declined.mode == "scope_declined"
    assert "buy, sell or hold advice" in declined.answer_text
    assert declined.cited_evidence == []


def test_explain_finding_unknown_company_is_404() -> None:
    """An unknown company returns 404, not a guessed explanation (M7-08)."""
    db = MagicMock()
    with patch.object(
        m7_api,
        "get_company",
        side_effect=ValidationDomainError("not_found", 404),
    ):
        with pytest.raises(ExplainDomainError) as exc_info:
            m7_api.explain_finding(db, "no-such-company", "RULE-001")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_explain_finding_no_validated_data_is_422() -> None:
    """A company with no validated statements returns 422 (M7-08)."""
    db = MagicMock()
    with (
        patch.object(m7_api, "get_company", return_value=MagicMock()),
        patch.object(m7_api, "list_valid_statements", return_value=[]),
    ):
        with pytest.raises(ExplainDomainError) as exc_info:
            m7_api.explain_finding(db, COMPANY_ID, "RULE-001")
    assert exc_info.value.code == "insufficient_data"
    assert exc_info.value.status_code == 422


def test_explain_finding_no_run_or_unknown_rule_is_404() -> None:
    """No persisted findings, or a rule with no finding, returns 404 (M7-08)."""
    db = MagicMock()
    finding = make_finding("RULE-001", triggered=True)
    with (
        patch.object(m7_api, "get_company", return_value=MagicMock()),
        patch.object(m7_api, "list_valid_statements", return_value=["stmt"]),
        patch.object(
            m7_api,
            "list_latest_findings",
            side_effect=RiskDomainError("not_found", 404),
        ),
    ):
        with pytest.raises(ExplainDomainError) as exc_info:
            m7_api.explain_finding(db, COMPANY_ID, "RULE-001")
    assert exc_info.value.code == "not_found"
    with (
        patch.object(m7_api, "get_company", return_value=MagicMock()),
        patch.object(m7_api, "list_valid_statements", return_value=["stmt"]),
        patch.object(m7_api, "list_latest_findings", return_value=[finding]),
    ):
        with pytest.raises(ExplainDomainError) as exc_info:
            m7_api.explain_finding(db, COMPANY_ID, "RULE-999")
    assert exc_info.value.code == "not_found"
    assert exc_info.value.status_code == 404


def test_explain_report_happy_path_verifies_metric_numbers() -> None:
    """A report explanation verifies its metric numbers (M7-01, M7-06)."""
    db = MagicMock()
    report = make_report()
    patches = _patched_company(db)
    patches.append(patch.object(m7_api, "build_report", return_value=report))
    with patches[0], patches[1], patches[2]:
        explanation = m7_api.explain_report(db, COMPANY_ID, adapter=FakeLlmAdapter())
    assert explanation.mode == "llm_verified"
    assert "0.120000" in explanation.answer_text
    assert all(check.supported for check in explanation.claims)


def test_explain_report_load_failure_keeps_its_code() -> None:
    """A report build failure is never misreported as 404 (M7-08)."""
    db = MagicMock()
    with (
        patch.object(m7_api, "get_company", return_value=MagicMock()),
        patch.object(m7_api, "list_valid_statements", return_value=["stmt"]),
        patch.object(
            m7_api,
            "build_report",
            side_effect=ReportDomainError("internal_error", 500),
        ),
    ):
        with pytest.raises(ExplainDomainError) as exc_info:
            m7_api.explain_report(db, COMPANY_ID)
    assert exc_info.value.code == "internal_error"
    assert exc_info.value.status_code == 500


def test_verify_statements_pure_path() -> None:
    """The pure verify path needs no database (M7-06)."""
    evidence = [make_evidence(result="0.120000")]
    good = [
        ExplanationStatement(
            kind="number", text="Net margin is 0.12.", value="0.12", evidence_index=0
        )
    ]
    bad = [
        ExplanationStatement(
            kind="number", text="Net margin is 0.99.", value="0.99", evidence_index=0
        )
    ]
    verified = m7_api.verify_statements(good, evidence)
    assert verified.mode == "llm_verified"
    assert verified.answer_text == "Net margin is 0.12."
    fallback = m7_api.verify_statements(bad, evidence)
    assert fallback.mode == "deterministic_fallback"
    assert "0.12" in fallback.answer_text
    assert "0.99" not in fallback.answer_text


def test_explain_report_selects_latest_period_per_metric_for_prompt() -> None:
    """Multi-year reports send only the latest period per metric to the LLM prompt."""
    db = MagicMock()
    older = make_metric("MET-005", Decimal("0.150000"), period_end=date(2023, 9, 30))
    newer = make_metric("MET-005", Decimal("0.120000"), period_end=date(2024, 9, 30))
    report = make_report(metrics=[older, newer])
    seen: list[LlmPrompt] = []

    class _CapturingAdapter(FakeLlmAdapter):
        def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
            seen.append(prompt)
            return super().explain(prompt, deadline_seconds)

    patches = _patched_company(db)
    patches.append(patch.object(m7_api, "build_report", return_value=report))
    with patches[0], patches[1], patches[2]:
        explanation = m7_api.explain_report(db, COMPANY_ID, adapter=_CapturingAdapter())
    assert explanation.mode == "llm_verified"
    assert len(seen) == 1
    results_in_prompt = [e.result for e in seen[0].evidence]
    assert "0.120000" in results_in_prompt
    assert "0.150000" not in results_in_prompt


def test_explain_evidence_returns_verified_llm_and_falls_back_safely() -> None:
    """explain_evidence verifies LLM output in the caller's language and falls back safely."""
    import json

    import httpx

    from app.contracts.assistant import VerifiedExplanation
    from app.modules.m7_explain_verify.adapters.failover_llm_adapter import FailoverLlmAdapter
    from app.modules.m7_explain_verify.adapters.gemini_llm_adapter import GeminiLlmAdapter
    from app.modules.m7_explain_verify.adapters.groq_llm_adapter import GroqLlmAdapter
    from app.modules.m7_explain_verify.adapters.provider_config import load_llm_settings

    evidence = [make_evidence(result="0.120000")]
    ctx = m7_api.EvidenceContext(
        metric_id="MET-005",
        metric_name="Net margin",
        period="2024-09-30",
        unit="ratio",
        currency="USD",
        as_of="2024-10-15",
    )
    fallback = VerifiedExplanation(
        answer_text="Deterministic fallback net margin.",
        mode="deterministic_fallback",
        language="en",
        cited_evidence=evidence,
        generated_at=datetime.now(UTC),
    )
    assert (
        m7_api.explain_evidence(
            subject="assistant answer",
            question="What is the net margin?",
            evidence=evidence,
            contexts=[ctx],
            language="en",
            fallback_explanation=fallback,
        )
        == fallback
    )

    llm = load_llm_settings()
    gemini_down = GeminiLlmAdapter(
        llm,
        "test-gemini-key",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda req: httpx.Response(503, json={"error": "busy"}))
        ),
    )
    groq_ok_body = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "statements": [
                                {
                                    "kind": "number",
                                    "text": "Net margin for 2024-09-30 is 12.0%.",
                                    "value": "0.120000",
                                    "evidence_index": 0,
                                },
                                {
                                    "kind": "plain",
                                    "text": "This comes from SEC_EDGAR filing data.",
                                },
                            ]
                        }
                    )
                }
            }
        ],
        "usage": {"prompt_tokens": 100, "completion_tokens": 30},
        "model": "openai/gpt-oss-120b",
    }
    groq_ok = GroqLlmAdapter(
        llm,
        "test-groq-key",
        http_client=httpx.Client(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=groq_ok_body))
        ),
    )
    failover = FailoverLlmAdapter([gemini_down, groq_ok], llm)
    verified = m7_api.explain_evidence(
        subject="assistant answer",
        question="What is the net margin?",
        evidence=evidence,
        contexts=[ctx],
        language="en",
        fallback_explanation=fallback,
        adapter=failover,
    )
    assert verified.mode == "llm_verified"
    assert verified.language == "en"
    assert "Net margin for 2024-09-30 is 12.0%." in verified.answer_text
    assert verified.cited_evidence == evidence

    tampered = FakeLlmAdapter(
        draft_override=LlmDraft(
            statements=[
                ExplanationStatement(
                    kind="number",
                    text="Net margin is 99.0%.",
                    value="0.990000",
                    evidence_index=0,
                )
            ]
        )
    )
    blocked = m7_api.explain_evidence(
        subject="assistant answer",
        question="What is the net margin?",
        evidence=evidence,
        contexts=[ctx],
        language="en",
        fallback_explanation=fallback,
        adapter=tampered,
    )
    assert blocked.mode == "deterministic_fallback"
    assert blocked.answer_text == fallback.answer_text
    assert "99.0%" not in blocked.answer_text
