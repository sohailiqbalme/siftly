# m4_risk — rule registry: the 8 catalogue rules, names from config (FR-5, FR-6).
"""Names come from config/risk_rules.yaml (single source of truth, as M3
does for metric names); the rule-test text comes from the catalogue
(docs/04-specs/risk-rules.md). The registry raises if the YAML and the 8
rule functions disagree, so a rule with no documentation entry is never
silently built (FR-21.6)."""

from dataclasses import dataclass

from app.core.config import load_domain_config
from app.modules.m4_risk.domain.thresholds import RULE_IDS

RULE_TEST_TEXT: dict[str, str] = {
    "RULE-001": "Current ratio is below its config value, "
    "or quick ratio is below its config value.",
    "RULE-002": "Net margin is below its config value, or net income is negative.",
    "RULE-003": "Debt-to-equity is above its config value, "
    "or interest coverage is below its config value.",
    "RULE-004": "Free cash flow is negative, or free cash flow margin is below its config value.",
    "RULE-005": "Gross margin or operating margin falls for a set number of periods in a row.",
    "RULE-006": "Net income rises from last period and operating cash flow falls from last period.",
    "RULE-007": "Revenue rises from last period and operating cash flow falls, "
    "or receivables growth is higher than revenue growth.",
    "RULE-008": "A needed input is missing, a filing is stale, "
    "or a check in FR-3 fails for that input.",
}


@dataclass(frozen=True)
class RuleDefinition:
    """One catalogue rule: its id, its config name, and its catalogue test."""

    rule_id: str
    name: str
    test: str


def rule_definitions() -> tuple[RuleDefinition, ...]:
    """Load all 8 rule definitions; raise if config and catalogue disagree."""
    cfg = load_domain_config("risk_rules.yaml")
    entries = cfg.get("rules", [])
    names: dict[str, str] = {}
    for entry in entries:
        rule_id = str(entry["id"])
        names[rule_id] = str(entry["name"])
    missing = [rule_id for rule_id in RULE_IDS if rule_id not in names]
    if missing:
        raise ValueError(f"risk_rules.yaml is missing rule(s): {missing}")
    unknown = [rule_id for rule_id in names if rule_id not in RULE_IDS]
    if unknown:
        raise ValueError(f"risk_rules.yaml carries unknown rule(s): {unknown}")
    missing_text = [rule_id for rule_id in RULE_IDS if rule_id not in RULE_TEST_TEXT]
    if missing_text:
        raise ValueError(f"Rule registry is missing catalogue test text for: {missing_text}")
    return tuple(
        RuleDefinition(rule_id=rule_id, name=names[rule_id], test=RULE_TEST_TEXT[rule_id])
        for rule_id in RULE_IDS
    )


def rule_name(rule_id: str) -> str:
    """Return one rule's config name, or raise for an unknown rule id."""
    for definition in rule_definitions():
        if definition.rule_id == rule_id:
            return definition.name
    raise ValueError(f"Unknown rule id: {rule_id}")
