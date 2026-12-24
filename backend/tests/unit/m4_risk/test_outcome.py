# m4_risk — unit tests for the finding builder (FR-5, FR-9).

from datetime import date

import pytest

from app.modules.m4_risk.domain.outcome import build_finding, metric_source, threshold_input
from tests.unit.m4_risk.example_inputs import PERIOD_END, make_inputs

pytestmark = pytest.mark.unit


def test_build_finding_labels_a_fired_rule_as_risk() -> None:
    """A triggered finding is a risk finding with its Evidence record."""
    finding = build_finding(
        rule_id="RULE-001",
        name="Liquidity risk",
        inputs=make_inputs(),
        triggered=True,
        reason="Current ratio 2 is below the threshold.",
        result="risk finding: rule fired",
        affected_periods=[PERIOD_END],
        evidence_inputs={"MET-009": "2"},
        formula="Current ratio is below its config value.",
        source="SEC_EDGAR",
        filing_or_field="accn-2024",
    )
    assert finding.label == "risk_finding"
    assert finding.triggered is True
    assert finding.threshold_version == "0.1.0-provisional"
    assert finding.affected_periods == [PERIOD_END]
    assert finding.evidence.output_label == "rule_produced"
    assert finding.evidence.version == "0.1.0-provisional"
    assert finding.evidence.result == "risk finding: rule fired"
    assert finding.finding_id


def test_build_finding_labels_a_clean_rule_as_neutral() -> None:
    """A finding that does not fire is a neutral observation."""
    finding = build_finding(
        rule_id="RULE-001",
        name="Liquidity risk",
        inputs=make_inputs(),
        triggered=False,
        reason="Ratios are above the threshold.",
        result="neutral observation: rule did not fire",
        affected_periods=[PERIOD_END],
        evidence_inputs={"MET-009": "2"},
        formula="Current ratio is below its config value.",
        source="SEC_EDGAR",
        filing_or_field="accn-2024",
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False
    assert finding.evidence.output_label == "rule_produced"


def test_metric_source_uses_the_first_available_metric() -> None:
    """The finding source is the first available metric's Evidence source."""
    source, filing = metric_source(make_inputs(), "MET-009", "MET-010")
    assert source == "SEC_EDGAR"
    assert filing == "accn-2024"


def test_metric_source_falls_back_to_the_statement() -> None:
    """With no metric at all, the source falls back to the statement."""
    source, filing = metric_source(make_inputs(metrics={}), "MET-009")
    assert source == "SEC_EDGAR"
    assert filing == "accn-stmt-2024"


def test_threshold_input_shows_null_plainly() -> None:
    """An unset threshold is recorded as null, never hidden or guessed."""
    assert threshold_input(None) == "null (not_configured, not set in config)"
    assert threshold_input("1.5") == "1.5"
    assert threshold_input(date(2024, 9, 30)) == "2024-09-30"
