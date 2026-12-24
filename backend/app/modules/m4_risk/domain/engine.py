# m4_risk — engine: run all 8 catalogue rules over validated inputs (FR-5).
"""One rule raising unexpectedly never aborts a run: the engine records
that rule as a neutral observation stating it could not be judged, and the
other rules still run (fault isolation, AGENTS.md)."""

import logging
from collections.abc import Callable

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.outcome import build_finding
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT, rule_definitions
from app.modules.m4_risk.domain.rule_001_liquidity import evaluate_liquidity
from app.modules.m4_risk.domain.rule_002_profitability import evaluate_profitability
from app.modules.m4_risk.domain.rule_003_leverage import evaluate_leverage
from app.modules.m4_risk.domain.rule_004_free_cash_flow import evaluate_free_cash_flow
from app.modules.m4_risk.domain.rule_005_margin_pressure import evaluate_margin_pressure
from app.modules.m4_risk.domain.rule_006_profit_cash_divergence import (
    evaluate_profit_cash_divergence,
)
from app.modules.m4_risk.domain.rule_007_sales_cash_divergence import (
    evaluate_sales_cash_divergence,
)
from app.modules.m4_risk.domain.rule_008_data_quality import evaluate_data_quality
from app.modules.m4_risk.domain.thresholds import RULE_IDS

logger = logging.getLogger(__name__)

RuleFunction = Callable[[RuleInputs], RiskFinding]

RULE_FUNCTIONS: dict[str, RuleFunction] = {
    "RULE-001": evaluate_liquidity,
    "RULE-002": evaluate_profitability,
    "RULE-003": evaluate_leverage,
    "RULE-004": evaluate_free_cash_flow,
    "RULE-005": evaluate_margin_pressure,
    "RULE-006": evaluate_profit_cash_divergence,
    "RULE-007": evaluate_sales_cash_divergence,
    "RULE-008": evaluate_data_quality,
}


def _unjudged_finding(rule_id: str, inputs: RuleInputs, reason: str) -> RiskFinding:
    """Record one rule as a neutral observation stating it could not be judged."""
    name = next(
        (d.name for d in rule_definitions() if d.rule_id == rule_id),
        rule_id,
    )
    return build_finding(
        rule_id=rule_id,
        name=name,
        inputs=inputs,
        triggered=False,
        reason=reason,
        result="neutral observation: cannot judge",
        affected_periods=[inputs.period_end],
        evidence_inputs={},
        formula=RULE_TEST_TEXT[rule_id],
        source="M4 risk engine",
        filing_or_field=f"rules for {inputs.company_id}",
        include_threshold_distances=False,
    )


def evaluate_one_rule(rule_id: str, inputs: RuleInputs) -> RiskFinding:
    """Evaluate one catalogue rule, or raise ValueError for an unknown rule id.

    A rule disabled in config, or not applicable to the company's
    sector, returns an explicit neutral finding — never a silent pass.
    """
    evaluate = RULE_FUNCTIONS.get(rule_id)
    if evaluate is None:
        raise ValueError(f"Unknown rule id: {rule_id}")
    if not inputs.thresholds.is_enabled(rule_id):
        return _unjudged_finding(
            rule_id, inputs, f"{rule_id} is disabled in config, so it was not evaluated."
        )
    if not inputs.thresholds.applies_to_sector(rule_id, inputs.sector):
        name = next((d.name for d in rule_definitions() if d.rule_id == rule_id), rule_id)
        return build_finding(
            rule_id=rule_id,
            name=name,
            inputs=inputs,
            triggered=False,
            reason=(
                f"{rule_id} does not apply to the {inputs.sector} sector "
                "under the configured sector applicability."
            ),
            result="neutral observation: not applicable",
            affected_periods=[inputs.period_end],
            evidence_inputs={},
            formula=RULE_TEST_TEXT[rule_id],
            source="M4 risk engine",
            filing_or_field=f"rules for {inputs.company_id}",
            include_threshold_distances=False,
        )
    return evaluate(inputs)


def evaluate_all_rules(inputs: RuleInputs) -> list[RiskFinding]:
    """Evaluate all 8 catalogue rules in order; one failure never aborts the run."""
    findings: list[RiskFinding] = []
    for rule_id in RULE_IDS:
        try:
            findings.append(evaluate_one_rule(rule_id, inputs))
        except Exception:  # One failed rule must not abort the run.
            # The user-visible reason stays generic: the raw exception (which
            # can carry paths, SQL, or provider detail) is logged server-side
            # only and never reaches a finding a user can read.
            logger.exception("Rule %s could not be judged for %s", rule_id, inputs.company_id)
            findings.append(
                _unjudged_finding(
                    rule_id,
                    inputs,
                    "This rule could not be judged.",
                )
            )
    return findings
