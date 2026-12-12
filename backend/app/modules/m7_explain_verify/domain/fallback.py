"""Deterministic fallback answers built from evidence only (FR-11, M7-03).

When verification fails, the system shows one of these plain template
answers — never the unverified LLM text and never a guessed number.
The report fallback is the plain company summary (latest period,
grouped sentences, formatted figures); a single finding falls back to
its plain-words sentence. No metric or rule codes, no internal field
names, no raw reason strings are shown.
"""

from decimal import Decimal, InvalidOperation

from app.contracts.evidence import Evidence
from app.contracts.report import CompanyReport
from app.contracts.risk import RiskFinding
from app.core.plain_format import format_plain_number
from app.modules.m7_explain_verify.domain.company_summary import (
    build_company_summary,
    finding_sentence,
)

_NO_EVIDENCE = {
    "en": "No verified evidence is available for this explanation.",
    "ur": "اس وضاحت کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں۔",
}
_NO_FIGURES = {
    "en": "No computed figures or findings are available to explain for this company.",
    "ur": "اس کمپنی کے لیے وضاحت کے واسطے کوئی شمار شدہ اعداد یا نتائج دستیاب نہیں ہیں۔",
}
_EVIDENCE_LINE = {
    "en": "Verified figure from {source}: {value}.",
    "ur": "ماخذ {source} سے تصدیق شدہ عدد: {value}۔",
}
_FINDING_NOT_RAISED = {
    "en": "This risk check did not raise a finding for the period checked.",
    "ur": "اس خطرے کی جانچ نے جانچی گئی مدت کے لیے کوئی نتیجہ نہیں اٹھایا۔",
}
_FINDING_NOT_JUDGED_LIMITS = {
    "en": "This risk check was not judged; its limits have not been set yet.",
    "ur": "یہ خطرے کی جانچ نہیں پرکھی گئی؛ اس کی حدیں ابھی مقرر نہیں ہوئیں۔",
}
_FINDING_NOT_JUDGED_DATA = {
    "en": "This risk check was not judged; some data was missing.",
    "ur": "یہ خطرے کی جانچ نہیں پرکھی گئی؛ کچھ ڈیٹا موجود نہیں تھا۔",
}


def _lang(language: str) -> str:
    return language if language in _NO_EVIDENCE else "en"


def fallback_for_evidence(evidence: list[Evidence], language: str = "en") -> str:
    """Template lines for caller-supplied evidence (the `verify` path).

    One line per Evidence record with a numeric result, naming its
    source and the figure in plain form. With no numeric evidence
    there is nothing verified to show, and the text says so.
    """
    lang = _lang(language)
    lines: list[str] = []
    for record in evidence:
        try:
            value = Decimal(record.result)
        except InvalidOperation:
            continue
        lines.append(
            _EVIDENCE_LINE[lang].format(source=record.source, value=format_plain_number(value))
        )
    if not lines:
        return _NO_EVIDENCE[lang]
    return " ".join(lines)


def fallback_for_finding(finding: RiskFinding, language: str = "en") -> str:
    """One plain template line for a single finding.

    Triggered findings read as their plain-words sentence; a check
    that was not judged says so honestly (limits not set yet, or data
    missing) instead of quoting its internal reason.
    """
    lang = _lang(language)
    if finding.triggered:
        return finding_sentence(lang, finding)
    markers = f"{finding.evidence.result} {finding.reason}".lower()
    if "threshold not set" in markers or "thresholds are not set" in markers:
        return _FINDING_NOT_JUDGED_LIMITS[lang]
    if "insufficient data" in markers:
        return _FINDING_NOT_JUDGED_DATA[lang]
    return _FINDING_NOT_RAISED[lang]


def fallback_for_report(report: CompanyReport, language: str = "en") -> str:
    """The plain company summary for a whole report (latest period).

    Grouped short sentences with formatted figures and risk findings
    in plain words — never a dump of every metric for every period.
    """
    lang = _lang(language)
    results = list(report.metrics.results) if report.metrics.status == "available" else []
    findings = list(report.findings.findings) if report.findings.status == "available" else []
    summary = build_company_summary(results, findings, lang)
    if not summary.statements:
        return _NO_FIGURES[lang]
    return summary.text
