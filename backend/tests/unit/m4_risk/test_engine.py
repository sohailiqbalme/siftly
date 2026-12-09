# m4_risk — unit tests for the rule engine (FR-5).

import pytest

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain import engine
from app.modules.m4_risk.domain.inputs import RuleInputs
from tests.unit.m4_risk.example_inputs import make_inputs

pytestmark = pytest.mark.unit


def test_engine_runs_all_eight_rules_in_catalogue_order() -> None:
    """The engine returns exactly one finding per catalogue rule, in order."""
    findings = engine.evaluate_all_rules(make_inputs())
    assert [f.rule_id for f in findings] == [
        "RULE-001",
        "RULE-002",
        "RULE-003",
        "RULE-004",
        "RULE-005",
        "RULE-006",
        "RULE-007",
        "RULE-008",
    ]
    assert all(f.evidence.output_label == "rule_produced" for f in findings)
    assert all(f.finding_id for f in findings)


def test_engine_default_test_company_fires_only_the_receivables_divergence() -> None:
    """Default TEST inputs: null thresholds; only the receivables divergence fires."""
    findings = {f.rule_id: f for f in engine.evaluate_all_rules(make_inputs())}
    assert findings["RULE-001"].triggered is False
    assert "not set" in findings["RULE-001"].reason
    assert findings["RULE-002"].triggered is False
    assert findings["RULE-003"].triggered is False
    assert findings["RULE-004"].triggered is False
    assert findings["RULE-005"].triggered is False
    assert findings["RULE-006"].triggered is False
    assert findings["RULE-007"].triggered is True
    assert "receivables grew by" in findings["RULE-007"].reason
    assert findings["RULE-008"].triggered is False
    assert "No FR-3 validation result exists" in findings["RULE-008"].reason


def test_engine_evaluates_one_rule_by_id() -> None:
    """One rule id evaluates just that rule."""
    finding = engine.evaluate_one_rule("RULE-006", make_inputs())
    assert finding.rule_id == "RULE-006"
    assert finding.triggered is False


def test_engine_rejects_an_unknown_rule_id() -> None:
    """An unknown rule id is an error, never a guessed finding."""
    with pytest.raises(ValueError, match="Unknown rule id"):
        engine.evaluate_one_rule("RULE-999", make_inputs())


def test_engine_records_a_failing_rule_without_aborting_the_run(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One rule raising still leaves 8 findings; the failed one says it could not be judged.

    m-P19: the user-visible reason stays generic — the raw exception is
    logged server-side only, never interpolated into the finding.
    """

    def _boom(_inputs: RuleInputs) -> RiskFinding:
        raise RuntimeError("synthetic rule failure")

    monkeypatch.setitem(engine.RULE_FUNCTIONS, "RULE-001", _boom)
    with caplog.at_level("ERROR", logger="app.modules.m4_risk.domain.engine"):
        findings = engine.evaluate_all_rules(make_inputs())
    assert len(findings) == 8
    first = findings[0]
    assert first.rule_id == "RULE-001"
    assert first.label == "neutral_observation"
    assert first.triggered is False
    assert "could not be judged" in first.reason
    assert "synthetic rule failure" not in first.reason
    assert "synthetic rule failure" in caplog.text
    assert findings[6].rule_id == "RULE-007"
    assert findings[6].triggered is True
