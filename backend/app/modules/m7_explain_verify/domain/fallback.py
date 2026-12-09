"""Deterministic fallback answers built from evidence only (FR-11, M7-03).

When verification fails, the system shows one of these template answers
— never the unverified LLM text and never a guessed number. Every word
and number comes from the Evidence and findings given.

TODO(supervisor): confirm the English template wording and the Urdu
translation of these templates (handover decision D36).
"""

from app.contracts.evidence import Evidence
from app.contracts.report import CompanyReport
from app.contracts.risk import RiskFinding


def fallback_for_evidence(evidence: list[Evidence]) -> str:
    """Template lines for caller-supplied evidence (the `verify` path).

    One line per Evidence record, naming its source and result. With no
    evidence there is nothing verified to show, and the text says so.
    """
    if not evidence:
        return "No verified evidence is available for this explanation."
    lines = [
        f"Evidence from {record.source}, {record.filing_or_field}: {record.result}."
        for record in evidence
    ]
    return " ".join(lines)


def fallback_for_finding(finding: RiskFinding) -> str:
    """One template line for a single finding, from its evidence only."""
    evidence = finding.evidence
    return (
        f"Finding {finding.rule_id} ({finding.name}): {finding.reason} "
        f"Evidence: {evidence.source}, {evidence.filing_or_field}. "
        f"Result: {evidence.result}."
    )


def fallback_for_report(report: CompanyReport) -> str:
    """Template lines for a whole report: one per computed metric, one per finding."""
    lines: list[str] = []
    if report.metrics.status == "available":
        for result in report.metrics.results:
            if result.status == "computed" and result.value is not None:
                lines.append(
                    f"Metric {result.name} ({result.metric_id}) "
                    f"for {result.period_end}: {result.value}."
                )
    if report.findings.status == "available":
        for finding in report.findings.findings:
            lines.append(f"Finding {finding.rule_id}: {finding.reason}")
    if not lines:
        return "No computed figures or findings are available to explain for this company."
    return " ".join(lines)
