"""English and Urdu answer templates (FR-17, M8-06).

All user-facing answer wording lives here, in English and Urdu, so no
template text is hard-coded in the ask flow. Numbers, tickers, formulas
and source names are inserted unchanged in both languages (FR-17).
Dynamic reason text produced by the analysis stays in English inside a
Urdu sentence — it is system-generated content, not template wording
(limitation, D43).

The English decline text is NOT here: an out-of-scope answer returns
M7's scope-guard decline unchanged, so there is only one source of
truth for it. Only the Urdu decline is drafted here.

TODO(supervisor): confirm every Urdu template below (handover decision
D43, following Step 9 decision D36). No supervisor wording exists yet;
these drafts are the build's wording, not confirmed translations.
"""

from __future__ import annotations

from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerMetricComparison
from app.contracts.risk import RiskFinding

SUPPORTED_LANGUAGES: tuple[str, str] = ("en", "ur")

_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "not_available": "No verified evidence is available for this question.",
        "not_available_reason": (
            "No verified evidence is available for this question: {reason}."
        ),
        "unmatched": (
            "I can't answer that question from this company's analysis. "
            "I can explain its figures and findings, using only the verified evidence."
        ),
        "metric": (
            "{name} ({metric_id}) for {period_end}: {value}. "
            "Formula: {formula}. Source: {source}, {filing_or_field}."
        ),
        "metric_unavailable": (
            "{name} ({metric_id}) for {period_end}: not available — {reason}."
        ),
        "definition": "{name} ({metric_id}): {formula}.",
        "recorded_value": "The recorded value is {value}.",
        # Mirrors M7's fallback_for_finding wording so single-rule and
        # multi-finding answers read the same.
        "finding": (
            "Finding {rule_id} ({name}): {reason} "
            "Evidence: {source}, {filing_or_field}. Result: {result}."
        ),
        "comparison": (
            "{name} ({metric_id}) for {period_end}: target {target_value}; "
            "peer median {median} (range {minimum} to {maximum}). "
            "Formula: {formula}. Source: {source}, {filing_or_field}."
        ),
        "comparison_unavailable": "{name} ({metric_id}): not comparable — {reason}.",
    },
    # TODO(supervisor): confirm the Urdu wording of every template below (D43).
    "ur": {
        "not_available": "اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں۔",
        "not_available_reason": (
            "اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں: {reason}۔"
        ),
        "unmatched": (
            "میں اس سوال کا جواب اس کمپنی کے تجزیے سے نہیں دے سکتا۔ "
            "میں اس کے اعداد و شمار اور نتائج کی وضاحت کر سکتا ہوں، "
            "صرف تصدیق شدہ شواہد کی بنیاد پر۔"
        ),
        "decline": (
            "میں اس سوال کا جواب نہیں دے سکتا۔ میں اس کمپنی کے تجزیے کے "
            "اعداد و شمار اور نتائج کی وضاحت کر سکتا ہوں، صرف تصدیق شدہ "
            "شواہد کی بنیاد پر۔ میں خرید، فروخت یا ہولڈ کا مشورہ، قیمت کی "
            "پیش گوئی، یا ذاتی مشورہ نہیں دیتا۔"
        ),
        "metric": (
            "{name} ({metric_id}) برائے {period_end}: {value}۔ "
            "فارمولا: {formula}۔ ماخذ: {source}، {filing_or_field}۔"
        ),
        "metric_unavailable": (
            "{name} ({metric_id}) برائے {period_end}: دستیاب نہیں — {reason}۔"
        ),
        "definition": "{name} ({metric_id}): {formula}۔",
        "recorded_value": "ریکارڈ شدہ قدر {value} ہے۔",
        "finding": (
            "Finding {rule_id} ({name}): {reason} "
            "شواہد: {source}، {filing_or_field}۔ نتیجہ: {result}۔"
        ),
        "comparison": (
            "{name} ({metric_id}) برائے {period_end}: ہدف {target_value}؛ "
            "ہم عصر کمپنیوں کا وسط {median} (حد {minimum} سے {maximum} تک)۔ "
            "فارمولا: {formula}۔ ماخذ: {source}، {filing_or_field}۔"
        ),
        "comparison_unavailable": (
            "{name} ({metric_id}): موازنہ ممکن نہیں — {reason}۔"
        ),
    },
}


def _text(language: str, key: str) -> str:
    """Return one template, failing closed on an unknown language."""
    templates = _TEMPLATES.get(language)
    if templates is None:
        raise ValueError(f"Unsupported language: {language}")
    return templates[key]


def not_available_text(language: str, reason: str = "") -> str:
    """The not-available answer, with the reason when there is one."""
    if reason:
        return _text(language, "not_available_reason").format(reason=reason)
    return _text(language, "not_available")


def unmatched_text(language: str) -> str:
    """The answer for a question matching no intent."""
    return _text(language, "unmatched")


def decline_text(language: str) -> str:
    """The Urdu scope decline (D36/D43 draft).

    English declines come from M7's scope guard unchanged — there is
    only one source of truth for that text — so this raises for "en".
    """
    if language != "ur":
        raise ValueError("English declines come from the M7 scope guard, not M8 templates")
    return _text(language, "decline")


def metric_line(language: str, result: MetricResult) -> str:
    """One cited line for a metric result, or its not-available line.

    The displayed value is the Evidence result string verbatim, so the
    text and the verified number statement always agree.
    """
    evidence = result.evidence
    if result.status == "computed":
        return _text(language, "metric").format(
            name=result.name,
            metric_id=result.metric_id,
            period_end=result.period_end.isoformat(),
            value=evidence.result,
            formula=evidence.formula,
            source=evidence.source,
            filing_or_field=evidence.filing_or_field,
        )
    return _text(language, "metric_unavailable").format(
        name=result.name,
        metric_id=result.metric_id,
        period_end=result.period_end.isoformat(),
        reason=result.reason,
    )


def definition_line(language: str, name: str, metric_id: str, formula: str) -> str:
    """One definition line: the name, id and formula from its Evidence."""
    return _text(language, "definition").format(
        name=name, metric_id=metric_id, formula=formula
    )


def recorded_value_text(language: str, value: str) -> str:
    """A short line stating one verified value (for a second number claim)."""
    return _text(language, "recorded_value").format(value=value)


def comparison_unavailable_text(language: str, name: str, metric_id: str, reason: str) -> str:
    """The not-comparable line for a metric, with its reason."""
    return _text(language, "comparison_unavailable").format(
        name=name, metric_id=metric_id, reason=reason
    )


def finding_line(language: str, finding: RiskFinding) -> str:
    """One cited line for a risk finding, from its reason and Evidence."""
    evidence = finding.evidence
    return _text(language, "finding").format(
        rule_id=finding.rule_id,
        name=finding.name,
        reason=finding.reason,
        source=evidence.source,
        filing_or_field=evidence.filing_or_field,
        result=evidence.result,
    )


def comparison_line(
    language: str,
    comparison: PeerMetricComparison,
    target_result: MetricResult,
) -> str:
    """One cited line for a peer comparison, or its not-comparable line."""
    if comparison.status != "comparable" or comparison.peer_median is None:
        return _text(language, "comparison_unavailable").format(
            name=comparison.name,
            metric_id=comparison.metric_id,
            reason=comparison.reason,
        )
    evidence = comparison.evidence
    return _text(language, "comparison").format(
        name=comparison.name,
        metric_id=comparison.metric_id,
        period_end=target_result.period_end.isoformat(),
        target_value=target_result.evidence.result,
        median=str(comparison.peer_median),
        minimum=str(comparison.peer_min),
        maximum=str(comparison.peer_max),
        formula=evidence.formula,
        source=evidence.source,
        filing_or_field=evidence.filing_or_field,
    )
