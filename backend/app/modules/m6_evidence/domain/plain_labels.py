"""Plain public labels for machine status values in exports.

Embedded machine tokens inside free-text reasons/summaries are
plain-rendered too (`plain_text`), so a user-facing XLSX/PDF/CSV
cell never shows raw ``not_available``/``passed=True`` wording.

One job: turn internal status strings (``not_available``,
``insufficient_data``, ``triggered``...) into words a reader
understands, for the human-facing PDF/XLSX/CSV exports. The JSON
bundle keeps the machine-readable contract unchanged.
"""

from __future__ import annotations

import re as _re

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


# Only snake_case machine tokens are replaced inside free text, so
# ordinary words ("available", "passed") in a plain sentence — or
# in an already-plain label such as "Not available" — stay as written.
_MACHINE_TOKEN = _re.compile(
    r"\b(" + "|".join(sorted((k for k in _LABELS if "_" in k), key=len, reverse=True)) + r")\b"
)
_PASSED_EQUALS = _re.compile(r"\bpassed\s*=\s*(True|False)\b", _re.IGNORECASE)


def plain_text(value: str) -> str:
    """Free text with embedded machine status tokens in plain words.

    Only known status tokens are replaced; identifiers, URLs and
    filing references (which may contain underscores) are untouched.
    """
    text = _PASSED_EQUALS.sub(
        lambda match: "Passed" if match.group(1).lower() == "true" else "Not passed",
        str(value),
    )
    return _MACHINE_TOKEN.sub(lambda match: _LABELS[match.group(1)], text)
