# m4_risk — unit tests for threshold parsing and loading (FR-6).

from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from app.modules.m4_risk.domain.thresholds import load_thresholds, parse_thresholds

pytestmark = pytest.mark.unit


def test_parse_thresholds_reads_shipped_project_defined_values() -> None:
    """The shipped config parses: D103 project-defined values, version kept."""
    raw = yaml.safe_load(
        (Path(__file__).resolve().parents[4] / "config" / "risk_rules.yaml").read_text(
            encoding="utf-8"
        )
    )
    parsed = parse_thresholds(raw)
    assert parsed.version == "1.0.0-project-defined"
    assert parsed.min_current_ratio == Decimal("1.2")
    assert parsed.min_quick_ratio == Decimal("0.8")
    assert parsed.min_net_margin == Decimal("0.02")
    assert parsed.max_debt_to_equity == Decimal("2.0")
    assert parsed.min_interest_coverage == Decimal("2.0")
    assert parsed.min_fcf_margin == Decimal("0.02")
    assert parsed.consecutive_declining_periods == 2
    # Financials excluded from RULE-001/003/004; Unknown still judged.
    for rule_id in ("RULE-001", "RULE-003", "RULE-004"):
        assert not parsed.applies_to_sector(rule_id, "Financials")
        assert parsed.applies_to_sector(rule_id, "Unknown")
        assert parsed.applies_to_sector(rule_id, "Technology")
    for rule_id in ("RULE-002", "RULE-005", "RULE-006", "RULE-007", "RULE-008"):
        assert parsed.applies_to_sector(rule_id, "Financials")
    for rule_id in ("RULE-001", "RULE-002", "RULE-003", "RULE-004", "RULE-005"):
        assert parsed.rule_status[rule_id] == "project_defined_screening"


def test_parse_thresholds_reads_set_values() -> None:
    """A test-only mapping with numbers parses to Decimals (fixture only)."""
    parsed = parse_thresholds(
        {
            "threshold_version": "0.1.0-test",
            "rules": [
                {
                    "id": "RULE-001",
                    "thresholds": {"min_current_ratio": 1.5, "min_quick_ratio": 1},
                },
                {"id": "RULE-002", "thresholds": {"min_net_margin": 0.05}},
                {
                    "id": "RULE-003",
                    "thresholds": {"max_debt_to_equity": 2, "min_interest_coverage": 3},
                },
                {"id": "RULE-004", "thresholds": {"min_fcf_margin": 0.02}},
                {"id": "RULE-005", "thresholds": {"consecutive_declining_periods": 2}},
                {"id": "RULE-006", "thresholds": {}},
                {"id": "RULE-007", "thresholds": {}},
                {"id": "RULE-008", "thresholds": {}},
            ],
        }
    )
    assert parsed.min_current_ratio == Decimal("1.5")
    assert parsed.min_quick_ratio == Decimal("1")
    assert parsed.min_net_margin == Decimal("0.05")
    assert parsed.max_debt_to_equity == Decimal("2")
    assert parsed.min_interest_coverage == Decimal("3")
    assert parsed.min_fcf_margin == Decimal("0.02")
    assert parsed.consecutive_declining_periods == 2


def test_parse_thresholds_rejects_unknown_rule() -> None:
    """An unknown rule id in the config is an error, never silently ignored."""
    raw = {
        "threshold_version": "0.1.0-test",
        "rules": [{"id": "RULE-999", "thresholds": {}}],
    }
    with pytest.raises(ValueError, match="Unknown rule id"):
        parse_thresholds(raw)


def test_parse_thresholds_rejects_missing_rule() -> None:
    """A config missing one of the 8 rules is an error."""
    raw = {
        "threshold_version": "0.1.0-test",
        "rules": [{"id": "RULE-001", "thresholds": {}}],
    }
    with pytest.raises(ValueError, match="missing rule"):
        parse_thresholds(raw)


def test_parse_thresholds_rejects_unknown_threshold_key() -> None:
    """An unknown threshold key for a rule is an error."""
    raw = {
        "threshold_version": "0.1.0-test",
        "rules": [
            {"id": "RULE-001", "thresholds": {"min_current_ratio": 1, "bogus_key": 2}},
            {"id": "RULE-002", "thresholds": {}},
            {"id": "RULE-003", "thresholds": {}},
            {"id": "RULE-004", "thresholds": {}},
            {"id": "RULE-005", "thresholds": {}},
            {"id": "RULE-006", "thresholds": {}},
            {"id": "RULE-007", "thresholds": {}},
            {"id": "RULE-008", "thresholds": {}},
        ],
    }
    with pytest.raises(ValueError, match="Unknown threshold key"):
        parse_thresholds(raw)


def test_parse_thresholds_rejects_non_numeric_value() -> None:
    """A threshold that is not a number is an error."""
    raw = {
        "threshold_version": "0.1.0-test",
        "rules": [
            {"id": "RULE-001", "thresholds": {"min_current_ratio": "high"}},
            {"id": "RULE-002", "thresholds": {}},
            {"id": "RULE-003", "thresholds": {}},
            {"id": "RULE-004", "thresholds": {}},
            {"id": "RULE-005", "thresholds": {}},
            {"id": "RULE-006", "thresholds": {}},
            {"id": "RULE-007", "thresholds": {}},
            {"id": "RULE-008", "thresholds": {}},
        ],
    }
    with pytest.raises(ValueError, match="not a number"):
        parse_thresholds(raw)


def test_parse_thresholds_rejects_zero_period_count() -> None:
    """RULE-005 needs at least 1 declining period; 0 is an error."""
    raw = {
        "threshold_version": "0.1.0-test",
        "rules": [
            {"id": "RULE-001", "thresholds": {}},
            {"id": "RULE-002", "thresholds": {}},
            {"id": "RULE-003", "thresholds": {}},
            {"id": "RULE-004", "thresholds": {}},
            {"id": "RULE-005", "thresholds": {"consecutive_declining_periods": 0}},
            {"id": "RULE-006", "thresholds": {}},
            {"id": "RULE-007", "thresholds": {}},
            {"id": "RULE-008", "thresholds": {}},
        ],
    }
    with pytest.raises(ValueError, match="at least 1"):
        parse_thresholds(raw)


def test_load_thresholds_reads_a_changed_config_value(tmp_path: Path) -> None:
    """FR-6: a threshold changed in config is used, with no code change."""
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "risk_rules.yaml").write_text(
        'threshold_version: "0.2.0-test"\n'
        "rules:\n"
        "  - id: RULE-001\n    thresholds: {min_current_ratio: 1.25, min_quick_ratio: null}\n"
        "  - id: RULE-002\n    thresholds: {min_net_margin: null}\n"
        "  - id: RULE-003\n"
        "    thresholds: {min_interest_coverage: null, max_debt_to_equity: null}\n"
        "  - id: RULE-004\n    thresholds: {min_fcf_margin: null}\n"
        "  - id: RULE-005\n    thresholds: {consecutive_declining_periods: null}\n"
        "  - id: RULE-006\n    thresholds: {}\n"
        "  - id: RULE-007\n    thresholds: {}\n"
        "  - id: RULE-008\n    thresholds: {}\n",
        encoding="utf-8",
    )
    loaded = load_thresholds(config_dir=config_dir)
    assert loaded.version == "0.2.0-test"
    assert loaded.min_current_ratio == Decimal("1.25")
    assert loaded.min_quick_ratio is None


def _full_rules_raw(**overrides: object) -> dict[str, object]:
    """A valid 8-rule raw mapping, with per-rule overrides applied by id."""
    rules: list[dict[str, object]] = [
        {"id": f"RULE-{n:03d}", "thresholds": {}} for n in range(1, 9)
    ]
    for rule_id, thresholds in overrides.items():
        for rule in rules:
            if rule["id"] == rule_id:
                rule["thresholds"] = thresholds
    return {"threshold_version": "0.1.0-test", "rules": rules}


def test_parse_thresholds_rejects_duplicate_rule_id() -> None:
    """m-T08: the same rule id twice in risk_rules.yaml is an error."""
    raw = _full_rules_raw()
    raw["rules"].append({"id": "RULE-001", "thresholds": {}})  # type: ignore[attr-defined]
    with pytest.raises(ValueError, match="Duplicate rule id"):
        parse_thresholds(raw)


def test_parse_thresholds_rejects_empty_version() -> None:
    """m-T08: a missing or blank threshold_version is an error."""
    raw = _full_rules_raw()
    raw["threshold_version"] = "   "
    with pytest.raises(ValueError, match="threshold_version"):
        parse_thresholds(raw)
    raw2 = _full_rules_raw()
    del raw2["threshold_version"]
    with pytest.raises(ValueError, match="threshold_version"):
        parse_thresholds(raw2)


def test_parse_thresholds_rejects_rules_not_a_list() -> None:
    """m-T08: a 'rules' value that is not a list is an error."""
    with pytest.raises(ValueError, match="'rules' list"):
        parse_thresholds({"threshold_version": "0.1.0-test", "rules": {"id": "RULE-001"}})


def test_parse_thresholds_rejects_entry_not_a_mapping() -> None:
    """m-T08: a rule entry that is not a mapping is an error."""
    raw = {"threshold_version": "0.1.0-test", "rules": ["RULE-001"]}
    with pytest.raises(ValueError, match="must be a mapping"):
        parse_thresholds(raw)


def test_parse_thresholds_rejects_thresholds_not_a_mapping() -> None:
    """m-T08: a rule whose thresholds are not a mapping is an error."""
    raw = _full_rules_raw(**{"RULE-001": ["not", "a", "mapping"]})
    with pytest.raises(ValueError, match="thresholds mapping"):
        parse_thresholds(raw)


def test_parse_thresholds_rejects_bool_threshold_and_bool_period() -> None:
    """m-T08: a bool is not a number threshold and not a whole period count."""
    raw = _full_rules_raw(**{"RULE-001": {"min_current_ratio": True}})
    with pytest.raises(ValueError, match="must be a number"):
        parse_thresholds(raw)
    raw2 = _full_rules_raw(**{"RULE-005": {"consecutive_declining_periods": True}})
    with pytest.raises(ValueError, match="must be a whole number"):
        parse_thresholds(raw2)


def test_parse_thresholds_rejects_non_finite_values() -> None:
    """Issue 7: NaN/Infinity thresholds are malformed, never judged against."""
    for bad in ("nan", "NaN", "inf", "-infinity", float("nan"), float("inf")):
        raw = _full_rules_raw(**{"RULE-001": {"min_current_ratio": bad}})
        with pytest.raises(ValueError, match="finite number"):
            parse_thresholds(raw)


def test_parse_thresholds_rejects_malformed_version() -> None:
    """Issue 7: threshold_version must be MAJOR.MINOR.PATCH(+label)."""
    for bad in ("1", "v1.0.0", "0.1", "latest", 1):
        raw = _full_rules_raw()
        raw["threshold_version"] = bad
        with pytest.raises(ValueError, match="threshold_version"):
            parse_thresholds(raw)
    raw = _full_rules_raw()
    raw["threshold_version"] = " 1.2.3-confirmed "
    assert parse_thresholds(raw).version == "1.2.3-confirmed"


def test_parse_thresholds_rejects_unknown_top_level_and_entry_keys() -> None:
    """Issue 7: a typo'd config key is an error, never silently ignored."""
    raw = _full_rules_raw()
    raw["threshhold_version"] = "0.1.0-test"
    with pytest.raises(ValueError, match="Unknown top-level key"):
        parse_thresholds(raw)

    raw = _full_rules_raw()
    raw["rules"][0]["threshholds"] = {}  # type: ignore[index]
    with pytest.raises(ValueError, match="Unknown key"):
        parse_thresholds(raw)


def test_parse_thresholds_error_names_rule_key_and_value() -> None:
    """Issue 7: a malformed threshold error says exactly what to fix."""
    raw = _full_rules_raw(**{"RULE-003": {"max_debt_to_equity": "high"}})
    with pytest.raises(ValueError) as exc_info:
        parse_thresholds(raw)
    message = str(exc_info.value)
    assert "RULE-003" in message
    assert "max_debt_to_equity" in message
    assert "high" in message
    assert "null" in message


def test_threshold_set_refuses_non_finite_direct_construction() -> None:
    """Issue 7: a NaN threshold cannot reach a rule by any path."""
    from app.modules.m4_risk.domain.thresholds import ThresholdSet

    with pytest.raises(ValueError, match="finite"):
        ThresholdSet(version="0.1.0-test", min_current_ratio=Decimal("NaN"))
    with pytest.raises(ValueError, match="threshold_version"):
        ThresholdSet(version="latest")
    # Null remains the explicit not-set state.
    assert ThresholdSet(version="0.1.0-provisional").min_current_ratio is None


def test_load_thresholds_malformed_yaml_file_is_a_clear_error(tmp_path: Path) -> None:
    """Issue 7: a broken risk_rules.yaml file fails closed with a reason."""
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "risk_rules.yaml").write_text(
        'threshold_version: "0.1.0-test"\nrules: [unclosed\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="not valid YAML"):
        load_thresholds(config_dir=config_dir)
