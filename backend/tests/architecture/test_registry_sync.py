"""Registry sync tests: config/*.yaml matches documented formulas and risk rules."""

from pathlib import Path

import pytest

from app.core.config import load_domain_config

pytestmark = pytest.mark.invariant

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_metrics_registry_syncs_with_formulas_doc() -> None:
    """All 26 metrics in config/metrics.yaml exist uniquely and are documented (FR-21.6)."""
    cfg = load_domain_config("metrics.yaml")
    metrics = cfg.get("metrics", [])
    assert len(metrics) == 26
    ids = [m["id"] for m in metrics]
    assert len(set(ids)) == 26

    formulas_doc = (REPO_ROOT / "docs" / "04-specs" / "formulas.md").read_text(encoding="utf-8")
    for metric in metrics:
        assert metric["name"] in formulas_doc, f"Undocumented metric in formulas.md: {metric}"


def test_risk_rules_registry_syncs_with_risk_rules_doc() -> None:
    """All 8 risk rules in config/risk_rules.yaml exist uniquely and are documented."""
    cfg = load_domain_config("risk_rules.yaml")
    rules = cfg.get("rules", [])
    assert len(rules) == 8
    ids = [r["id"] for r in rules]
    assert len(set(ids)) == 8

    rules_doc = (REPO_ROOT / "docs" / "04-specs" / "risk-rules.md").read_text(encoding="utf-8")
    for rule in rules:
        assert rule["id"] in rules_doc, f"Undocumented rule in risk-rules.md: {rule['id']}"


def test_llm_and_rate_limit_configs_preserve_tbd_and_sec_limit() -> None:
    """config/llm.yaml and config/rate_limits.yaml keep TBD values uninvented and SEC=10."""
    llm_cfg = load_domain_config("llm.yaml")
    assert llm_cfg["provider"] is None
    assert llm_cfg["model"] is None
    assert llm_cfg["byok_enabled"] is False
    assert llm_cfg["fallback_mode"] == "deterministic"

    rate_cfg = load_domain_config("rate_limits.yaml")
    assert rate_cfg["sec_edgar"]["requests_per_second"] == 10
