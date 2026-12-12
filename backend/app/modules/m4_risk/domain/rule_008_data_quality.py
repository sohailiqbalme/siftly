# m4_risk — RULE-008 data quality: missing, stale, or failed FR-3 inputs (FR-5).

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.outcome import build_finding
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT


def evaluate_data_quality(inputs: RuleInputs) -> RiskFinding:
    """Fire when the FR-3 validation result names a missing, stale, or failed input.

    No threshold: the test is the validation result itself. When no
    validation report exists at all, the rule returns a neutral observation
    stating it cannot judge — absence of a report is unknown quality, not
    bad quality.
    """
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
        # The finding reason quotes each flag's own reason, which can
        # carry figures (values, tolerances); record it as an input so
        # those numbers are evidence-backed when the reason is shown.
        "flag reasons": (
            "; ".join(f"{flag.code} for {flag.field}: {flag.reason}" for flag in report.flags)
            if report is not None
            else ""
        ),
    }
    if report is None:
        return build_finding(
            rule_id="RULE-008",
            name="Data quality",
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
    problems.extend(f"missing input '{name}'" for name in report.missing_inputs)
    problems.extend(f"stale input '{name}'" for name in report.stale_inputs)
    problems.extend(
        f"FR-3 check {flag.code} failed for {flag.field}: {flag.reason}"
        for flag in report.flags
        if flag.severity == "error"
    )
    warnings = [flag for flag in report.flags if flag.severity == "warning"]
    if problems:
        return build_finding(
            rule_id="RULE-008",
            name="Data quality",
            inputs=inputs,
            triggered=True,
            reason="; ".join(problems) + ".",
            result="risk finding: rule fired",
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
        name="Data quality",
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
