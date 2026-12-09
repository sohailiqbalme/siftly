# m4_risk — unit tests for the rule registry (FR-5, FR-6, FR-21.6).

import pytest

from app.modules.m4_risk.domain.registry import rule_definitions, rule_name

pytestmark = pytest.mark.unit


def test_registry_lists_all_eight_rules_in_catalogue_order() -> None:
    """The registry holds exactly the 8 catalogue rules, in order."""
    definitions = rule_definitions()
    assert [d.rule_id for d in definitions] == [
        "RULE-001",
        "RULE-002",
        "RULE-003",
        "RULE-004",
        "RULE-005",
        "RULE-006",
        "RULE-007",
        "RULE-008",
    ]
    assert all(d.name for d in definitions)
    assert all(d.test for d in definitions)


def test_registry_names_match_config() -> None:
    """Rule names come from config/risk_rules.yaml, not from code."""
    names = {d.rule_id: d.name for d in rule_definitions()}
    assert names["RULE-001"] == "Liquidity risk"
    assert names["RULE-006"] == "Divergence - profit up, cash down"
    assert names["RULE-008"] == "Data quality"


def test_rule_name_returns_one_name() -> None:
    """One rule id returns its config name."""
    assert rule_name("RULE-005") == "Margin pressure"


def test_rule_name_rejects_unknown_rule() -> None:
    """An unknown rule id is an error, never a guessed name."""
    with pytest.raises(ValueError, match="Unknown rule id"):
        rule_name("RULE-999")
