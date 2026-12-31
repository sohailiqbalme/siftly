# m4_risk — RULE-008 data quality: missing, stale, or failed FR-3 inputs (FR-5).
"""Provider state is separate from financial risk (AUD-028): a disabled
price provider (the shipped default, price.provider=none) or missing
credentials is an explicit not-available state, not corrupt data and
not a risk finding. Only genuinely missing/stale/invalid/corrupt
inputs that should exist fire the rule, labelled data_quality so it is
never read as a financial-risk judgement about the company.
"""

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.outcome import build_finding
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT, rule_name

# States where absent price bars are explained by configuration, not data.
_NOT_CONFIGURED_STATES = {"provider_disabled", "missing_credentials"}


def evaluate_data_quality(inputs: RuleInputs) -> RiskFinding:
    """Fire on missing/stale/failed inputs; never on an unconfigured provider."""
    report = inputs.validation_report
    evidence_inputs = {
        "validation passed": str(report.passed) if report is not None else "no report",
        "missing inputs": ", ".join(report.missing_inputs) if report is not None else "",
        "stale inputs": ", ".join(report.stale_inputs) if report is not None else "",
        "flags": (
            ", ".join(f"{flag.code} ({flag.severity})" for flag in report.flags)
            if report is not None
            else ""
        ),
        "flag reasons": (
            "; ".join(f"{flag.code} for {flag.field}: {flag.reason}" for flag in report.flags)
            if report is not None
            else ""
        ),
        "price_data_state": inputs.price_data_state,
        "price_data_detail": inputs.price_data_detail,
    }
    if report is None:
        return build_finding(
            rule_id="RULE-008",
            name=rule_name("RULE-008"),
            inputs=inputs,
            triggered=False,
            reason=(
                "No FR-3 validation result exists for this company, "
                "so data quality cannot be judged."
            ),
            result="neutral observation: cannot judge",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-008"],
            source="M2 validation (FR-3)",
            filing_or_field=f"validation report for {inputs.company_id}",
        )
    problems: list[str] = []
    if not report.passed:
        problems.append("FR-3 validation did not pass")
    for name in report.missing_inputs:
        if name == "price_bars" and inputs.price_data_state in _NOT_CONFIGURED_STATES:
            continue  # explained by configuration, judged below as not_configured
        if name == "price_bars" and inputs.price_data_state == "unavailable":
            problems.append(
                "price bars unavailable from the configured provider"
                + (f" ({inputs.price_data_detail})" if inputs.price_data_detail else "")
            )
            continue
        problems.append(f"missing input '{name}'")
    problems.extend(f"stale input '{name}'" for name in report.stale_inputs)
    if inputs.price_data_state == "stale":
        problems.append(
            "price data is stale"
            + (f" ({inputs.price_data_detail})" if inputs.price_data_detail else "")
        )
    if inputs.price_data_state in ("invalid", "corrupt"):
        problems.append(
            f"price data is {inputs.price_data_state}"
            + (f" ({inputs.price_data_detail})" if inputs.price_data_detail else "")
        )
    problems.extend(
        f"FR-3 check {flag.code} failed for {flag.field}: {flag.reason}"
        for flag in report.flags
        if flag.severity == "error"
        and not (flag.field == "price_bars" and inputs.price_data_state in _NOT_CONFIGURED_STATES)
    )
    warnings = [
        flag
        for flag in report.flags
        if flag.severity == "warning"
        and not (flag.field == "price_bars" and inputs.price_data_state in _NOT_CONFIGURED_STATES)
    ]
    if problems:
        return build_finding(
            rule_id="RULE-008",
            name=rule_name("RULE-008"),
            inputs=inputs,
            triggered=True,
            reason="; ".join(problems) + ".",
            result="risk finding: data quality",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-008"],
            source="M2 validation (FR-3)",
            filing_or_field=f"validation report for {inputs.company_id}",
        )
    if inputs.price_data_state in _NOT_CONFIGURED_STATES and "price_bars" in report.missing_inputs:
        detail = (
            "the price provider is disabled in configuration"
            if inputs.price_data_state == "provider_disabled"
            else "price provider credentials are not configured"
        )
        return build_finding(
            rule_id="RULE-008",
            name=rule_name("RULE-008"),
            inputs=inputs,
            triggered=False,
            reason=(
                f"Price bars are not available because {detail} "
                "(not_configured); this is a configuration state, not "
                "corrupt data and not a financial risk finding. "
                "Statement inputs passed FR-3 checks."
            ),
            result="neutral observation: not_configured",
            affected_periods=[inputs.period_end],
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-008"],
            source="M2 validation (FR-3)",
            filing_or_field=f"validation report for {inputs.company_id}",
        )
    reason = "All FR-3 checks passed; no missing or stale inputs."
    if warnings:
        reason += (
            " Warnings noted: "
            + "; ".join(f"{flag.code} for {flag.field}: {flag.reason}" for flag in warnings)
            + "."
        )
    return build_finding(
        rule_id="RULE-008",
        name=rule_name("RULE-008"),
        inputs=inputs,
        triggered=False,
        reason=reason,
        result="neutral observation: rule did not fire",
        affected_periods=[inputs.period_end],
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-008"],
        source="M2 validation (FR-3)",
        filing_or_field=f"validation report for {inputs.company_id}",
    )
