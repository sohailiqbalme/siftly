"""Plain public labels for machine status values in exports.

One job: turn internal status strings (``not_available``,
``insufficient_data``, ``triggered``...) into words a reader
understands, for the human-facing PDF/XLSX/CSV exports. The JSON
bundle keeps the machine-readable contract unchanged.
"""

from __future__ import annotations

_LABELS: dict[str, str] = {
    "available": "Available",
    "not_available": "Not available",
    "computed": "Calculated",
    "insufficient_data": "Not available: not enough reported data",
    "not_applicable": "Does not apply to this company",
    "comparable": "Comparable",
    "not_comparable": "Not comparable",
    "triggered": "Finding raised",
    "not_triggered": "No finding raised",
    "risk_finding": "Risk finding",
    "neutral_observation": "Neutral observation",
    "included": "Included",
    "excluded": "Excluded",
    "fact": "Reported fact",
    "explanation": "Explanation",
    "scenario": "Scenario",
    "limitation": "Limitation",
    "methodology": "Methodology",
    "reference": "Reference",
    "known": "Known",
    "unknown": "Not recorded",
    "valid": "Checked",
    "provider_fact": "Reported figure",
    "derived": "Calculated figure",
    "project_rule": "Project check",
    "user_assumption": "Your assumption",
    "system_calculated": "Calculated by the system",
    "provider_retrieved": "Reported by the source",
    "rule_produced": "Produced by a check",
    "llm_generated": "Generated explanation",
    "passed": "Passed",
    "failed": "Failed",
    "true": "Yes",
    "false": "No",
}


def plain_label(value: str) -> str:
    """One machine status value in plain words (unknown values spaced)."""
    text = str(value).strip()
    if text.lower() in _LABELS:
        return _LABELS[text.lower()]
    return text.replace("_", " ")
