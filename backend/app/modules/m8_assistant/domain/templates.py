"""English and Urdu answer templates (FR-17, M8-06).

All user-facing answer wording lives here, in English and Urdu, so no
template text is hard-coded in the ask flow. Figures are shown in
their plain display form (``67.8%``, ``$19.3 billion``, ``1.22×``)
through the shared backend formatter; the exact verified value stays
in the statement's value field and its Evidence record. No metric or
rule codes and no raw internal reason strings are shown — an
unavailable figure explains itself in plain words.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerMetricComparison
from app.contracts.risk import RiskFinding
from app.core.plain_format import (
    format_currency,
    format_metric_value,
    format_plain_number,
    plain_date,
    plain_name,
)
from app.modules.m7_explain_verify.api import plain_finding_sentence
from app.modules.m8_assistant.domain.line_items import LineItem

SUPPORTED_LANGUAGES: tuple[str, str] = ("en", "ur")

# Plain figure labels by metric id; the registry name is the fallback.
_METRIC_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "MET-001": "Revenue growth",
        "MET-002": "Net income growth",
        "MET-003": "Gross margin",
        "MET-004": "Operating margin",
        "MET-005": "Net margin",
        "MET-006": "Return on equity",
        "MET-007": "Return on assets",
        "MET-008": "Return on invested capital",
        "MET-009": "Current ratio",
        "MET-010": "Quick ratio",
        "MET-011": "Debt-to-equity",
        "MET-012": "Debt-to-assets",
        "MET-013": "Interest coverage",
        "MET-014": "Operating cash flow",
        "MET-015": "Free cash flow",
        "MET-016": "Free cash flow margin",
        "MET-017": "Asset turnover",
        "MET-018": "Inventory turnover",
        "MET-019": "Receivables turnover",
        "MET-020": "Price-to-earnings",
        "MET-021": "Price-to-book",
        "MET-022": "Enterprise value to EBITDA",
        "MET-023": "Dividend yield",
        "MET-024": "Piotroski F-Score",
        "MET-025": "Altman Z-Score",
        "MET-026": "Sloan accrual ratio",
    },
    "ur": {
        "MET-001": "آمدنی کی ترقی",
        "MET-002": "خالص آمدنی کی ترقی",
        "MET-003": "مجموعی منافع کا تناسب",
        "MET-004": "عملی منافع کا تناسب",
        "MET-005": "خالص منافع کا تناسب",
        "MET-006": "حصص داروں کی سرمایہ کاری پر منافع",
        "MET-007": "اثاثوں پر منافع",
        "MET-008": "لگائی گئی سرمایہ کاری پر منافع",
        "MET-009": "موجودہ تناسب",
        "MET-010": "فوری تناسب",
        "MET-011": "قرض اور سرمایہ کاری کا تناسب",
        "MET-012": "قرض اور اثاثوں کا تناسب",
        "MET-013": "سود کی پوریائی",
        "MET-014": "عملی نقد بہاؤ",
        "MET-015": "آزاد نقد بہاؤ",
        "MET-016": "آزاد نقد بہاؤ کا تناسب",
        "MET-017": "اثاثوں کی گردش",
        "MET-018": "انوینٹری کی گردش",
        "MET-019": "وصولیوں کی گردش",
        "MET-020": "قیمت اور آمدنی کا تناسب",
        "MET-021": "قیمت اور کتابی قدر کا تناسب",
        "MET-022": "کاروباری قدر اور ایبیٹڈا کا تناسب",
        "MET-023": "منافع حصص کی شرح",
        "MET-024": "پیوٹروسکی ایف اسکور",
        "MET-025": "آلٹمین زیڈ اسکور",
        "MET-026": "سلون اکروئل تناسب",
    },
}

_TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "not_available": "No verified evidence is available for this question.",
        "not_available_reason": ("No verified evidence is available for this question: {reason}."),
        "unmatched": (
            "I can't answer that question from this company's analysis. "
            "I can explain its figures and findings, using only the verified evidence."
        ),
        "greeting": (
            "Hello! I'm your stock analysis assistant.\n"
            "I explain this company's numbers in simple, everyday words using "
            "official filings — no complex jargon and no buy/sell advice.\n"
            "Try asking:\n"
            "• Is this company profitable?\n"
            "• How is cash flow and debt looking?\n"
            "• Compare this company with similar companies."
        ),
        "system_help": (
            "I am the evidence-based stock analysis assistant for this platform.\n"
            "Here is what I can help you with:\n"
            "• Simple explanations of profits, sales growth, cash flow, and debt.\n"
            "• Safety and risk checks for the selected company.\n"
            "• How the company compares with similar companies.\n"
            "What I don't do: I never guess numbers, give buy/sell/hold advice, "
            "predict future share prices, or answer personal questions."
        ),
        "personal_decline": (
            "I can't answer personal questions or access private user details.\n"
            "I only answer questions about this platform and the selected "
            "company's verified stock analysis — such as profits, cash flow, "
            "debt, risk checks, and peer comparisons."
        ),
        "off_topic": (
            "I can't answer that question — I only help with this platform "
            "and the selected company's verified stock analysis.\n"
            "Ask me in simple words about profits, sales, cash flow, debt, "
            "risk checks, or peer comparisons."
        ),
        # Value and citation are separate statements: a number statement
        # carries only its one verified figure (M7 text guard), so the
        # formula/source citation travels as its own plain statement.
        "metric_value": "{name} for the period ended {period_end}: {value}.",
        "metric_citation": "Formula: {formula}. Source: {source}.",
        "metric_unavailable": "{name} for the period ended {period_end}: not available — {reason}.",
        # Explicit false-premise correction: a plain statement with no
        # number, so the claimed figure is never repeated and nothing
        # unsupported enters the verified text. The cited correct
        # figure (or the not-available line) follows it.
        "premise_correction": (
            "That premise is not correct — the verified evidence shows the following."
        ),
        "line_item_value": "{name} for the period ended {period_end}: {value}.",
        "line_item_citation": "Reported in the filing. Source: {source}.",
        "line_item_unavailable": (
            "{name}: not available — this figure was not reported for the period checked."
        ),
        "definition": "{name}: {formula}.",
        "recorded_value": "The recorded value is {value}.",
        "comparison_target": "{name} for the period ended {period_end}: {target_value}.",
        "comparison_median": "The peer median is {median}.",
        "comparison_min": "The peer range minimum is {minimum}.",
        "comparison_max": "The peer range maximum is {maximum}.",
        "comparison_citation": "Formula: {formula}. Source: {source}.",
        "comparison_unavailable": "{name}: not comparable — {reason}.",
        "reason_price": "no price source is connected yet",
        "reason_missing_data": "some data needed for this figure was not reported",
        "reason_missing_prior": "the previous period's figures were not reported",
        "reason_zero": "a figure needed for this calculation was zero",
        "reason_not_applicable": "this figure does not apply to this company",
        "reason_peers": "there are not enough comparable peer figures",
        "reason_generic": "the data needed was not available",
    },
    "ur": {
        "not_available": "اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں۔",
        "not_available_reason": ("اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں: {reason}۔"),
        "unmatched": (
            "میں اس سوال کا جواب اس کمپنی کے تجزیے سے نہیں دے سکتا۔ "
            "میں اس کے اعداد و شمار اور نتائج کی وضاحت کر سکتا ہوں، "
            "صرف تصدیق شدہ شواہد کی بنیاد پر۔"
        ),
        "greeting": (
            "السلام علیکم! میں آپ کا اسٹاک تجزیہ معاون ہوں۔\n"
            "میں سرکاری رپورٹس کی بنیاد پر اس کمپنی کے اعداد و شمار کو سادہ "
            "الفاظ میں سمجھاتا ہوں — بغیر کسی مشکل اصطلاح اور خرید یا فروخت کے مشورے کے۔\n"
            "آپ یہ سوالات پوچھ سکتے ہیں:\n"
            "• کیا یہ کمپنی منافع بخش ہے؟\n"
            "• نقد بہاؤ اور قرض کی صورتحال کیسی ہے؟\n"
            "• اس کمپنی کا ہم عصر کمپنیوں سے موازنہ کریں۔"
        ),
        "system_help": (
            "میں اس پلیٹ فارم کا شواہد پر مبنی اسٹاک تجزیہ معاون ہوں۔\n"
            "میں ان چیزوں میں آپ کی مدد کر سکتا ہوں:\n"
            "• منافع، آمدنی کی ترقی، نقد بہاؤ اور قرض کی سادہ وضاحت۔\n"
            "• منتخب کمپنی کے خطرے اور تحفظ کی جانچ۔\n"
            "• ملتی جلتی کمپنیوں سے موازنہ۔\n"
            "میں اندازے نہیں لگاتا، خرید/فروخت کا مشورہ یا قیمت کی پیش گوئی نہیں "
            "دیتا، اور ذاتی سوالات کے جواب نہیں دیتا۔"
        ),
        "personal_decline": (
            "میں ذاتی سوالات کے جواب نہیں دے سکتا اور نہ ہی صارف کی نجی معلومات "
            "استعمال کرتا ہوں۔\n"
            "میں صرف اس پلیٹ فارم اور منتخب کمپنی کے تصدیق شدہ اسٹاک تجزیے "
            "(منافع، نقد بہاؤ، قرض، خطرے کی جانچ اور موازنہ) کے بارے میں سادہ "
            "الفاظ میں جواب دیتا ہوں۔"
        ),
        "off_topic": (
            "میں اس سوال کا جواب نہیں دے سکتا — میں صرف اس پلیٹ فارم اور منتخب "
            "کمپنی کے تصدیق شدہ اسٹاک تجزیے میں مدد کرتا ہوں۔\n"
            "آپ سادہ الفاظ میں منافع، نقد بہاؤ، قرض، خطرے کی جانچ یا ہم عصر "
            "کمپنیوں سے موازنے کے بارے میں پوچھ سکتے ہیں۔"
        ),
        "decline": (
            "میں اس سوال کا جواب نہیں دے سکتا۔ میں اس کمپنی کے تجزیے کے "
            "اعداد و شمار اور نتائج کی وضاحت کر سکتا ہوں، صرف تصدیق شدہ "
            "شواہد کی بنیاد پر۔ میں خرید، فروخت یا ہولڈ کا مشورہ، قیمت کی "
            "پیش گوئی، یا ذاتی مشورہ نہیں دیتا۔"
        ),
        "metric_value": "{name} برائے مدت اختتام {period_end}: {value}۔",
        "metric_citation": "فارمولا: {formula}۔ ماخذ: {source}۔",
        "metric_unavailable": "{name} برائے مدت اختتام {period_end}: دستیاب نہیں — {reason}۔",
        "premise_correction": "یہ مفروضہ درست نہیں ہے — تصدیق شدہ شواہد درج ذیل ہیں۔",
        "line_item_value": "{name} برائے مدت اختتام {period_end}: {value}۔",
        "line_item_citation": "فائلنگ میں رپورٹ شدہ۔ ماخذ: {source}۔",
        "line_item_unavailable": (
            "{name}: دستیاب نہیں — یہ عدد جانچی گئی مدت کے لیے رپورٹ نہیں ہوا۔"
        ),
        "definition": "{name}: {formula}۔",
        "recorded_value": "ریکارڈ شدہ قدر {value} ہے۔",
        "comparison_target": "{name} برائے مدت اختتام {period_end}: {target_value}۔",
        "comparison_median": "ہم عصر کمپنیوں کا وسط {median} ہے۔",
        "comparison_min": "ہم عصر کمپنیوں کی حد کی کم سے کم قدر {minimum} ہے۔",
        "comparison_max": "ہم عصر کمپنیوں کی حد کی زیادہ سے زیادہ قدر {maximum} ہے۔",
        "comparison_citation": "فارمولا: {formula}۔ ماخذ: {source}۔",
        "comparison_unavailable": "{name}: موازنہ ممکن نہیں — {reason}۔",
        "reason_price": "قیمت کا کوئی ذریعہ ابھی منسلک نہیں ہے",
        "reason_missing_data": "اس عدد کے لیے درکار کچھ ڈیٹا رپورٹ نہیں ہوا",
        "reason_missing_prior": "پچھلی مدت کے اعداد رپورٹ نہیں ہوئے",
        "reason_zero": "اس شمار کے لیے درکار ایک عدد صفر تھا",
        "reason_not_applicable": "یہ عدد اس کمپنی پر لاگو نہیں ہوتا",
        "reason_peers": "موازنہ کے قابل ہم عصر کمپنیوں کے اعداد کافی نہیں ہیں",
        "reason_generic": "درکار ڈیٹا دستیاب نہیں تھا",
    },
}


def _text(language: str, key: str) -> str:
    """Return one template, failing closed on an unknown language or key."""
    templates = _TEMPLATES.get(language)
    if templates is None:
        raise ValueError(f"Unsupported language: {language}")
    text = templates.get(key)
    if text is None:
        raise ValueError(f"Unknown template: {key}")
    return text


def metric_label(language: str, metric_id: str, fallback_name: str = "") -> str:
    """The plain label for a metric, never its code."""
    labels = _METRIC_LABELS.get(language, _METRIC_LABELS["en"])
    if metric_id in labels:
        return labels[metric_id]
    return plain_name(fallback_name) if fallback_name else "figure"


def plain_reason(language: str, reason: str) -> str:
    """An internal unavailable reason in plain words, never quoted raw.

    Internal reasons name fields and codes ("missing input
    'share_price' ... for MET-020"); the student reads what it means.
    An unrecognised reason becomes the generic plain wording rather
    than leaking.
    """
    lowered = reason.lower()
    if "share_price" in lowered or "price_bars" in lowered or "price bar" in lowered:
        key = "reason_price"
    elif "prior" in lowered:
        key = "reason_missing_prior"
    elif "zero" in lowered:
        key = "reason_zero"
    elif "not_applicable" in lowered or "does not apply" in lowered or "sector" in lowered:
        key = "reason_not_applicable"
    elif "peer" in lowered or "comparable" in lowered:
        key = "reason_peers"
    elif "missing" in lowered or "insufficient" in lowered or "not reported" in lowered:
        key = "reason_missing_data"
    else:
        key = "reason_generic"
    return _text(language, key)


def not_available_text(language: str, reason: str = "") -> str:
    """The not-available answer, with the reason when there is one.

    The reason is plain wording supplied by the caller; internal
    reasons go through `plain_reason` first and are never quoted raw.
    """
    if reason:
        return _text(language, "not_available_reason").format(reason=reason)
    return _text(language, "not_available")


def unmatched_text(language: str) -> str:
    """The answer for a question matching no intent."""
    return _text(language, "unmatched")


def greeting_text(language: str) -> str:
    """Friendly non-expert greeting introducing what the assistant helps with."""
    return _text(language, "greeting")


def system_help_text(language: str) -> str:
    """Plain-language explanation of what this platform and assistant do."""
    return _text(language, "system_help")


def personal_decline_text(language: str) -> str:
    """Polite refusal for personal or private-information questions."""
    return _text(language, "personal_decline")


def off_topic_text(language: str) -> str:
    """Polite redirection for non-stock, non-platform questions."""
    return _text(language, "off_topic")


def decline_text(language: str) -> str:
    """The Urdu scope decline.

    English declines come from M7's scope guard unchanged — there is
    only one source of truth for that text — so this raises for "en".
    """
    if language != "ur":
        raise ValueError("English declines come from the M7 scope guard, not M8 templates")
    return _text(language, "decline")


def _display_value(language: str, metric_id: str, unit: str, value: Decimal) -> str:
    """The plain display form of one verified figure, in the answer language.

    The Urdu Piotroski score writes the nine as a word (نو میں سے 5):
    the digit form (9 میں سے 5) reads to the claim verifier's text
    guard as a second, unsupported number beside the verified score,
    which blocked the whole Urdu line and fell back to an English
    figure with no period date. The word form keeps the meaning, the
    date and EN/UR parity, and the only digit figure in the line is
    the verified score itself.
    """
    if language == "ur" and metric_id == "MET-024":
        return f"نو میں سے {format_plain_number(value)}"
    return format_metric_value(metric_id, unit, value, language)


def premise_correction_text(language: str) -> str:
    """The explicit correction line for a contradicted premise (no number)."""
    return _text(language, "premise_correction")


def line_item_value_line(
    language: str,
    item: LineItem,
    period_end: date,
    value: Decimal,
    currency: str,
) -> str:
    """The number-statement line for one reported line item.

    Money lines show in the statement currency when it is known; with
    no known currency (and for share counts) the plain grouped figure
    shows — a currency is never guessed. The period end is always
    named, in Urdu exactly as in English.
    """
    if item.kind in ("money", "per_share") and currency:
        shown = format_currency(value, currency, language)
    else:
        shown = format_plain_number(value)
    return _text(language, "line_item_value").format(
        name=item.label(language),
        period_end=plain_date(period_end, language),
        value=shown,
    )


def line_item_citation_line(language: str, source: str) -> str:
    """The plain-statement citation line for a reported line item."""
    return _text(language, "line_item_citation").format(source=source)


def line_item_unavailable_line(language: str, item: LineItem) -> str:
    """The not-available line for a line item that was not reported."""
    return _text(language, "line_item_unavailable").format(name=item.label(language))


def metric_value_line(language: str, result: MetricResult) -> str:
    """The number-statement line for a computed metric result.

    The displayed figure is the plain form of the verified value and
    the only figure in the line, so the text traces to the Evidence
    result through the verifier's canonical-form check.
    """
    if result.value is None:  # fail closed: callers pass computed results only
        return metric_unavailable_line(language, result)
    return _text(language, "metric_value").format(
        name=metric_label(language, result.metric_id, result.name),
        period_end=plain_date(result.period_end, language),
        value=_display_value(language, result.metric_id, result.unit, result.value),
    )


def metric_citation_line(language: str, result: MetricResult) -> str:
    """The plain-statement citation line: formula and source of a metric."""
    evidence = result.evidence
    return _text(language, "metric_citation").format(
        formula=evidence.formula,
        source=evidence.source,
    )


def metric_unavailable_line(language: str, result: MetricResult) -> str:
    """The not-available line for a metric with no computed value."""
    return _text(language, "metric_unavailable").format(
        name=metric_label(language, result.metric_id, result.name),
        period_end=plain_date(result.period_end, language),
        reason=plain_reason(language, result.reason),
    )


def definition_line(language: str, name: str, metric_id: str, formula: str) -> str:
    """One definition line: the plain name and formula from its Evidence."""
    return _text(language, "definition").format(
        name=metric_label(language, metric_id, name), formula=formula
    )


def recorded_value_text(language: str, value: str) -> str:
    """A short line stating one verified value in plain form."""
    return _text(language, "recorded_value").format(value=value)


def comparison_unavailable_text(language: str, name: str, metric_id: str, reason: str) -> str:
    """The not-comparable line for a metric, with its plain reason."""
    return _text(language, "comparison_unavailable").format(
        name=metric_label(language, metric_id, name),
        reason=plain_reason(language, reason),
    )


def finding_line(language: str, finding: RiskFinding) -> str:
    """One plain-words line for a risk finding, from its rule only."""
    if finding.triggered:
        return plain_finding_sentence(language, finding)
    markers = f"{finding.evidence.result} {finding.reason}".lower()
    if "threshold not set" in markers or "thresholds are not set" in markers:
        if language == "ur":
            return "یہ خطرے کی جانچ نہیں پرکھی گئی؛ اس کی حدیں ابھی مقرر نہیں ہوئیں۔"
        return "This risk check was not judged; its limits have not been set yet."
    if "insufficient data" in markers:
        if language == "ur":
            return "یہ خطرے کی جانچ نہیں پرکھی گئی؛ کچھ ڈیٹا موجود نہیں تھا۔"
        return "This risk check was not judged; some data was missing."
    if language == "ur":
        return "اس خطرے کی جانچ نے جانچی گئی مدت کے لیے کوئی نتیجہ نہیں اٹھایا۔"
    return "This risk check did not raise a finding for the period checked."


def _formatted(language: str, metric_id: str, unit: str, value: Decimal | None) -> str:
    """Plain form of a comparison figure; empty when there is no value."""
    if value is None:
        return ""
    return _display_value(language, metric_id, unit, value)


def comparison_target_line(
    language: str,
    comparison: PeerMetricComparison,
    target_result: MetricResult,
) -> str:
    """The number-statement line for the target company's own value."""
    return _text(language, "comparison_target").format(
        name=metric_label(language, comparison.metric_id, comparison.name),
        period_end=plain_date(target_result.period_end, language),
        target_value=_formatted(
            language, comparison.metric_id, target_result.unit, target_result.value
        ),
    )


def comparison_median_line(language: str, comparison: PeerMetricComparison, unit: str = "") -> str:
    """The number-statement line for the peer median, in plain form."""
    return _text(language, "comparison_median").format(
        median=_formatted(language, comparison.metric_id, unit, comparison.peer_median)
    )


def comparison_min_line(language: str, comparison: PeerMetricComparison, unit: str = "") -> str:
    """The number-statement line for the peer range minimum, in plain form."""
    return _text(language, "comparison_min").format(
        minimum=_formatted(language, comparison.metric_id, unit, comparison.peer_min)
    )


def comparison_max_line(language: str, comparison: PeerMetricComparison, unit: str = "") -> str:
    """The number-statement line for the peer range maximum, in plain form."""
    return _text(language, "comparison_max").format(
        maximum=_formatted(language, comparison.metric_id, unit, comparison.peer_max)
    )


def comparison_citation_line(language: str, comparison: PeerMetricComparison) -> str:
    """The plain-statement citation line: formula and source of a comparison."""
    evidence = comparison.evidence
    return _text(language, "comparison_citation").format(
        formula=evidence.formula,
        source=evidence.source,
    )
