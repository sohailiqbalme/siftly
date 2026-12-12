"""Unit tests for the M7 deterministic fallback and assembly (FR-11, M7-03)."""

from decimal import Decimal

import pytest

from app.contracts.assistant import ExplanationStatement
from app.modules.m7_explain_verify.domain.explanation import assemble_explanation
from app.modules.m7_explain_verify.domain.fallback import (
    fallback_for_evidence,
    fallback_for_finding,
    fallback_for_report,
)
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import (
    make_evidence,
    make_finding,
    make_metric,
    make_report,
)

pytestmark = pytest.mark.unit


def test_fallback_for_evidence_lists_each_record() -> None:
    """The verify-path fallback names each record's figure in plain form (M7-03)."""
    evidence = [make_evidence(result="0.120000"), make_evidence(result="0.100000")]
    text = fallback_for_evidence(evidence)
    assert "0.12" in text
    assert "0.10" in text
    assert "0.120000" not in text  # plain form, never the raw stored value
    assert fallback_for_evidence([]) == ("No verified evidence is available for this explanation.")


def test_fallback_for_finding_uses_only_evidence() -> None:
    """The finding fallback is the plain-words sentence, no codes or raw reason."""
    finding = make_finding("RULE-001", triggered=True)
    text = fallback_for_finding(finding)
    assert "liquidity finding was raised" in text
    assert "RULE-001" not in text
    assert finding.reason not in text


def test_fallback_for_report_lists_metrics_and_findings() -> None:
    """The report fallback is the plain summary: latest period, formatted (M7-03)."""
    report = make_report()
    text = fallback_for_report(report)
    assert "period ended 30 September 2024" in text
    assert "Net margin was 12.0%." in text
    assert "10.0%" not in text  # the older period is not dumped into the summary
    assert "MET-005" not in text
    assert "RULE-001" not in text
    assert "0.99" not in text


def test_fallback_for_report_with_nothing_to_explain_says_so() -> None:
    """An empty report falls back to a plain statement, never a guess (M7-03)."""
    report = make_report()
    empty = report.model_copy(
        update={
            "metrics": report.metrics.model_copy(
                update={
                    "status": "not_available",
                    "results": [],
                    "chart_series": [],
                    "reason": "no persisted metric run for this company yet",
                }
            ),
            "findings": report.findings.model_copy(
                update={
                    "status": "not_available",
                    "findings": [],
                    "reason": "no persisted risk run for this company yet",
                }
            ),
        }
    )
    text = fallback_for_report(empty)
    assert "No computed figures" in text


def test_assembly_shows_verified_text_when_all_claims_supported() -> None:
    """All-supported drafts are shown as llm_verified (M7-03)."""
    evidence = [make_finding("RULE-001", triggered=True).evidence]
    finding = make_finding("RULE-001", triggered=True)
    statements = [
        ExplanationStatement(kind="plain", text="Intro."),
        ExplanationStatement(
            kind="evaluative",
            text="This is a risk.",
            finding_id="finding-RULE-001",
            label="risk_finding",
        ),
    ]
    checks = verify_statements(statements, evidence, [finding])
    explanation = assemble_explanation(statements, checks, evidence, "fallback.")
    assert explanation.mode == "llm_verified"
    assert explanation.answer_text == "Intro. This is a risk."
    assert all(check.supported for check in explanation.claims)


def test_assembly_marks_a_supported_causal_claim_as_a_hypothesis() -> None:
    """A flagged causal claim is shown with the hypothesis marker (M7-02)."""
    statements = [
        ExplanationStatement(
            kind="causal", text="Margins fell because costs rose.", hypothesis=True
        )
    ]
    checks = verify_statements(statements, [])
    explanation = assemble_explanation(statements, checks, [], "fallback.")
    assert explanation.mode == "llm_verified"
    assert explanation.answer_text.startswith("Hypothesis: ")


def test_assembly_falls_back_when_any_claim_is_blocked() -> None:
    """One blocked claim switches the whole answer to the fallback (M7-03)."""
    evidence = [make_finding("RULE-001", triggered=True).evidence]
    statements = [
        ExplanationStatement(kind="plain", text="Intro."),
        ExplanationStatement(
            kind="number", text="Net margin is 0.99.", value="0.99", evidence_index=0
        ),
    ]
    checks = verify_statements(statements, evidence)
    explanation = assemble_explanation(statements, checks, evidence, "Fallback text.")
    assert explanation.mode == "deterministic_fallback"
    assert explanation.answer_text == "Fallback text."
    assert "0.99" not in explanation.answer_text
    assert explanation.claims[1].supported is False


def test_empty_draft_falls_back() -> None:
    """A draft with no statements shows the fallback, not an empty answer (M7-03)."""
    explanation = assemble_explanation([], [], [], "Fallback text.")
    assert explanation.mode == "deterministic_fallback"
    assert explanation.answer_text == "Fallback text."


def test_assembly_rejects_mismatched_statements_and_checks() -> None:
    """Statements and checks that do not line up are a programmer error (M7-03)."""
    with pytest.raises(ValueError, match="line up one-to-one"):
        assemble_explanation([ExplanationStatement(kind="plain", text="Hi.")], [], [], "fallback.")


def test_fallback_uses_metric_values_not_trends() -> None:
    """The report fallback shows stored metric values only (M7-03)."""
    metric = make_metric("MET-005", Decimal("0.120000"), with_trend=True)
    report = make_report(metrics=[metric])
    report = report.model_copy(
        update={
            "findings": report.findings.model_copy(
                update={
                    "status": "not_available",
                    "findings": [],
                    "reason": "no persisted risk run for this company yet",
                }
            )
        }
    )
    text = fallback_for_report(report)
    assert "Net margin was 12.0%." in text
