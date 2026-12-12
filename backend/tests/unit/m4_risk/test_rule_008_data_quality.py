# m4_risk — unit tests for RULE-008 data quality (FR-5).

import pytest

from app.contracts.canonical import DataQualityReport, QualityFlag
from app.modules.m4_risk.domain.rule_008_data_quality import evaluate_data_quality
from tests.unit.m4_risk.example_inputs import COMPANY_ID, make_inputs

pytestmark = pytest.mark.unit


def _report(
    *,
    passed: bool = True,
    missing: list[str] | None = None,
    stale: list[str] | None = None,
    flags: list[QualityFlag] | None = None,
) -> DataQualityReport:
    """One synthetic TEST FR-3 validation report."""
    return DataQualityReport(
        company_id=COMPANY_ID,
        passed=passed,
        missing_inputs=missing or [],
        stale_inputs=stale or [],
        flags=flags or [],
    )


def test_data_quality_fires_when_an_input_is_missing() -> None:
    """RULE-008: a missing input names the input in the finding."""
    finding = evaluate_data_quality(make_inputs(validation_report=_report(missing=["revenue"])))
    assert finding.rule_id == "RULE-008"
    assert finding.triggered is True
    assert "missing input 'revenue'" in finding.reason


def test_data_quality_fires_when_an_input_is_stale() -> None:
    """RULE-008: a stale input names the input in the finding."""
    finding = evaluate_data_quality(make_inputs(validation_report=_report(stale=["10-K FY2023"])))
    assert finding.triggered is True
    assert "stale input '10-K FY2023'" in finding.reason


def test_data_quality_fires_when_a_check_failed() -> None:
    """RULE-008: a failed FR-3 check names the check code and field."""
    finding = evaluate_data_quality(
        make_inputs(
            validation_report=_report(
                passed=False,
                flags=[
                    QualityFlag(
                        code="VAL-001", severity="error", field="revenue", reason="negative value"
                    )
                ],
            )
        )
    )
    assert finding.triggered is True
    assert "FR-3 check VAL-001 failed for revenue: negative value" in finding.reason
    assert "FR-3 validation did not pass" in finding.reason


def test_data_quality_passes_when_the_report_is_clean() -> None:
    """RULE-008: a passed report with no flags is a clean pass."""
    finding = evaluate_data_quality(make_inputs(validation_report=_report()))
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "All FR-3 checks passed" in finding.reason


def test_data_quality_notes_warnings_without_firing() -> None:
    """RULE-008: a warning flag is noted, not fired on."""
    finding = evaluate_data_quality(
        make_inputs(
            validation_report=_report(
                flags=[
                    QualityFlag(
                        code="VAL-009",
                        severity="warning",
                        field="filing",
                        reason="filing is old",
                    )
                ]
            )
        )
    )
    assert finding.triggered is False
    assert "Warnings noted" in finding.reason
    assert "VAL-009" in finding.reason


def test_data_quality_without_a_report_cannot_judge() -> None:
    """RULE-008: no validation report means cannot judge, not a fired finding."""
    finding = evaluate_data_quality(make_inputs(validation_report=None))
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert "No FR-3 validation result exists" in finding.reason
    assert "cannot be judged" in finding.reason


def test_data_quality_evidence_carries_flag_reasons_it_quotes() -> None:
    """RULE-008: a flag reason quoted in the finding (figures included)
    is recorded in the Evidence inputs, not left unbacked."""
    finding = evaluate_data_quality(
        make_inputs(
            validation_report=_report(
                passed=False,
                flags=[
                    QualityFlag(
                        code="VAL-001",
                        severity="error",
                        field="revenue",
                        reason="revenue -5 differs from the filing by 42",
                    )
                ],
            )
        )
    )
    assert "revenue -5 differs from the filing by 42" in finding.reason
    assert (
        "VAL-001 for revenue: revenue -5 differs from the filing by 42"
        in finding.evidence.inputs["flag reasons"]
    )
