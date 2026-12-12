"""Deterministic plain-language company summary (FR-10, FR-11, FR-17).

The summary a student reads first: the latest period only, grouped
short sentences (growth, profit, cash, debt and bills, efficiency,
scores), every figure in its plain display form, risk findings in
plain words. No metric or rule codes, no internal field names, no
unsettled-threshold wording, no advice or verdict words — and no
figure that is not a verified MetricResult from the chosen period.

The builder returns typed statements plus the evidence they cite, so
the same summary is verified by the claim verifier on the assistant
path and used as the deterministic fallback text on the explain path.
Each figure is its own number statement tied to its own Evidence, so
figures cannot be swapped between sentences without blocking.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.risk import RiskFinding
from app.core.plain_format import format_metric_value

# Headline metrics per group, in reading order. The full metric table
# stays in the report detail; the summary shows these only.
_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("growth", ("MET-001", "MET-002")),
    ("profit", ("MET-003", "MET-004", "MET-005", "MET-006")),
    ("cash", ("MET-014", "MET-015", "MET-016")),
    ("debt_bills", ("MET-009", "MET-010", "MET-011", "MET-013")),
    ("efficiency", ("MET-017", "MET-018", "MET-019")),
    ("scores", ("MET-024", "MET-025")),
    ("valuation", ("MET-020", "MET-023")),
)
_PRICE_METRICS = frozenset({"MET-020", "MET-021", "MET-022", "MET-023"})
_CODE_PATTERN = re.compile(r"\s*\((?:MET|RULE)-\d+\)|(?:MET|RULE)-\d+\s*")

_MONTHS_EN = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_MONTHS_UR = (
    "جنوری",
    "فروری",
    "مارچ",
    "اپریل",
    "مئی",
    "جون",
    "جولائی",
    "اگست",
    "ستمبر",
    "اکتوبر",
    "نومبر",
    "دسمبر",
)

_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "intro_year": "Here is a plain summary of the latest figures, for the year ended {date}.",
        "intro_period": (
            "Here is a plain summary of the latest figures, for the period ended {date}."
        ),
        "growth": "Growth.",
        "profit": "Profit.",
        "cash": "Cash.",
        "debt_bills": "Debt and bills.",
        "efficiency": "Efficiency.",
        "scores": "Overall scores.",
        "valuation": "Share price.",
        "risk": "Risk checks.",
        "risk_period": "Risk checks for the period ended {date}.",
        "price_missing": (
            "Share-price figures are not available yet; no price source is connected."
        ),
        "some_unavailable": "Some figures could not be calculated from the available data.",
        "risk_none": "No risk check raised a finding for this period.",
        "risk_not_judged_limits": (
            "Some risk checks were not judged; their limits have not been set yet. "
            "The figures above are shown without that judgement."
        ),
        "risk_not_judged_data": "Some risk checks were not judged; some data was missing.",
        "finding_unknown": "A risk finding was raised in the {name} check.",
    },
    "ur": {
        "intro_year": "یہ تازہ ترین اعداد و شمار کا سادہ خلاصہ ہے، سال برائے اختتام {date}۔",
        "intro_period": "یہ تازہ ترین اعداد و شمار کا سادہ خلاصہ ہے، مدت برائے اختتام {date}۔",
        "growth": "ترقی۔",
        "profit": "منافع۔",
        "cash": "نقد۔",
        "debt_bills": "قرض اور بل۔",
        "efficiency": "کارکردگی۔",
        "scores": "مجموعی اسکور۔",
        "valuation": "حصص کی قیمت۔",
        "risk": "خطرے کی جانچ۔",
        "risk_period": "مدت برائے اختتام {date} کے لیے خطرے کی جانچ۔",
        "price_missing": (
            "حصص کی قیمت کے اعداد ابھی دستیاب نہیں ہیں؛ قیمت کا کوئی ذریعہ منسلک نہیں ہے۔"
        ),
        "some_unavailable": "کچھ اعداد دستیاب ڈیٹا سے شمار نہیں ہو سکے۔",
        "risk_none": "اس مدت میں کسی خطرے کی جانچ نے کوئی نتیجہ نہیں اٹھایا۔",
        "risk_not_judged_limits": (
            "کچھ خطرے کی جانچیں اس لیے نہیں پرکھی گئیں کہ ان کی حدیں ابھی مقرر نہیں ہوئیں۔ "
            "اوپر کے اعداد اس فیصلے کے بغیر دکھائے گئے ہیں۔"
        ),
        "risk_not_judged_data": (
            "کچھ خطرے کی جانچیں اس لیے نہیں پرکھی گئیں کہ کچھ ڈیٹا موجود نہیں تھا۔"
        ),
        "finding_unknown": "{name} کی جانچ میں خطرے کا نتیجہ اٹھایا گیا۔",
    },
}

# One plain sentence per headline metric; {value} is the plain form.
_METRIC_SENTENCES: dict[str, dict[str, str]] = {
    "en": {
        "MET-001": "Revenue growth was {value} compared with the previous period.",
        "MET-002": "Net income growth was {value} compared with the previous period.",
        "MET-003": "Gross margin was {value}.",
        "MET-004": "Operating margin was {value}.",
        "MET-005": "Net margin was {value}.",
        "MET-006": "Return on equity was {value}.",
        "MET-014": "Operating cash flow was {value}.",
        "MET-015": "Free cash flow was {value}.",
        "MET-016": "Free cash flow margin was {value}.",
        "MET-009": "Current assets were {value} current bills.",
        "MET-010": "Cash-like assets were {value} current bills.",
        "MET-011": "Debt was {value} shareholders' equity.",
        "MET-013": "Operating profit covered interest costs {value}.",
        "MET-017": "Asset turnover was {value}.",
        "MET-018": "Inventory turnover was {value}.",
        "MET-019": "Receivables turnover was {value}.",
        "MET-024": "The Piotroski F-Score was {value}.",
        "MET-025": "The Altman Z-Score was {value}.",
        "MET-020": "Price-to-earnings was {value}.",
        "MET-023": "Dividend yield was {value}.",
    },
    "ur": {
        "MET-001": "پچھلی مدت کے مقابلے میں آمدنی کی ترقی {value} رہی۔",
        "MET-002": "پچھلی مدت کے مقابلے میں خالص آمدنی کی ترقی {value} رہی۔",
        "MET-003": "مجموعی منافع کا تناسب {value} رہا۔",
        "MET-004": "عملی منافع کا تناسب {value} رہا۔",
        "MET-005": "خالص منافع کا تناسب {value} رہا۔",
        "MET-006": "حصص داروں کی سرمایہ کاری پر منافع {value} رہا۔",
        "MET-014": "عملی نقد بہاؤ {value} رہا۔",
        "MET-015": "آزاد نقد بہاؤ {value} رہا۔",
        "MET-016": "آزاد نقد بہاؤ کا تناسب {value} رہا۔",
        "MET-009": "موجودہ اثاثے موجودہ بلوں کے {value} رہے۔",
        "MET-010": "نقد جیسے اثاثے موجودہ بلوں کے {value} رہے۔",
        "MET-011": "قرض حصص داروں کی سرمایہ کاری کا {value} رہا۔",
        "MET-013": "عملی منافع نے سود کے اخراجات کو {value} پورا کیا۔",
        "MET-017": "اثاثوں کی گردش {value} رہی۔",
        "MET-018": "انوینٹری کی گردش {value} رہی۔",
        "MET-019": "وصولیوں کی گردش {value} رہی۔",
        "MET-024": "پیوٹروسکی ایف اسکور {value} رہا۔",
        "MET-025": "آلٹمین زیڈ اسکور {value} رہا۔",
        "MET-020": "قیمت اور آمدنی کا تناسب {value} رہا۔",
        "MET-023": "منافع حصص کی شرح {value} رہی۔",
    },
}

# Plain wording for a triggered finding, by rule. Pattern only, no
# numbers and no verdict: the detail and its figures stay in the risk
# section of the report.
_FINDING_SENTENCES: dict[str, dict[str, str]] = {
    "en": {
        "RULE-001": (
            "A liquidity finding was raised: the current or quick ratio was below "
            "the limit set for this check."
        ),
        "RULE-002": (
            "A profitability finding was raised: net margin or net income crossed "
            "the limit set for this check."
        ),
        "RULE-003": (
            "A debt finding was raised: debt compared with equity, or interest "
            "cover, crossed the limit set for this check."
        ),
        "RULE-004": (
            "A cash-flow finding was raised: free cash flow or its margin crossed "
            "the limit set for this check."
        ),
        "RULE-005": (
            "A margin-pressure finding was raised: margins fell for several periods in a row."
        ),
        "RULE-006": (
            "Profit rose while operating cash flow fell compared with the previous period."
        ),
        "RULE-007": (
            "Sales rose while operating cash flow fell compared with the previous period."
        ),
        "RULE-008": (
            "A data-quality finding was raised: some input data was missing or out of date."
        ),
    },
    "ur": {
        "RULE-001": (
            "نقد دستیابی کا نتیجہ اٹھایا گیا: موجودہ یا فوری تناسب اس جانچ کے لیے "
            "مقرر حد سے نیچے رہا۔"
        ),
        "RULE-002": (
            "منافع کا نتیجہ اٹھایا گیا: خالص منافع کا تناسب یا خالص آمدنی اس جانچ "
            "کے لیے مقرر حد سے گزر گئی۔"
        ),
        "RULE-003": (
            "قرض کا نتیجہ اٹھایا گیا: سرمایہ کاری کے مقابلے میں قرض، یا سود کی "
            "پوریائی، اس جانچ کے لیے مقرر حد سے گزر گئی۔"
        ),
        "RULE-004": (
            "نقد بہاؤ کا نتیجہ اٹھایا گیا: آزاد نقد بہاؤ یا اس کا تناسب اس جانچ "
            "کے لیے مقرر حد سے گزر گیا۔"
        ),
        "RULE-005": (
            "منافع کے دباؤ کا نتیجہ اٹھایا گیا: منافع کے تناسب کئی مدتوں تک مسلسل گرتے رہے۔"
        ),
        "RULE-006": "پچھلی مدت کے مقابلے میں منافع بڑھا جبکہ عملی نقد بہاؤ گرا۔",
        "RULE-007": "پچھلی مدت کے مقابلے میں فروخت بڑھی جبکہ عملی نقد بہاؤ گرا۔",
        "RULE-008": ("ڈیٹا کے معیار کا نتیجہ اٹھایا گیا: کچھ ڈیٹا موجود نہیں تھا یا پرانا تھا۔"),
    },
}


@dataclass(frozen=True)
class SummaryDraft:
    """Summary statements plus the evidence and findings they cite."""

    statements: list[ExplanationStatement]
    evidence: list[Evidence]
    findings: list[RiskFinding] = field(default_factory=list)

    @property
    def text(self) -> str:
        """The summary as one text block (deterministic fallback use)."""
        return " ".join(statement.text for statement in self.statements)


def plain_date(day: date, language: str) -> str:
    """A period-end date in plain words: ``30 September 2025``."""
    months = _MONTHS_UR if language == "ur" else _MONTHS_EN
    return f"{day.day} {months[day.month - 1]} {day.year}"


def plain_name(name: str) -> str:
    """A display name with any metric/rule code stripped out."""
    cleaned = _CODE_PATTERN.sub("", name).strip(" -")
    return cleaned or "figure"


def finding_sentence(language: str, finding: RiskFinding) -> str:
    """One triggered finding in plain words, from its rule only."""
    sentences = _FINDING_SENTENCES.get(language, _FINDING_SENTENCES["en"])
    if finding.rule_id in sentences:
        return sentences[finding.rule_id]
    text = _TEXT.get(language, _TEXT["en"])
    return text["finding_unknown"].format(name=plain_name(finding.name))


def _not_judged_kind(finding: RiskFinding) -> str | None:
    """Why a finding was not judged: ``limits``, ``data``, or None.

    Read from the finding's own deterministic result/reason markers;
    the internal wording itself is never shown.
    """
    markers = f"{finding.evidence.result} {finding.reason}".lower()
    if "threshold not set" in markers or "thresholds are not set" in markers:
        return "limits"
    if "insufficient data" in markers:
        return "data"
    return None


def _choose_period(
    results: list[MetricResult],
    period_type_of: Callable[[MetricResult], str | None] | None,
) -> tuple[date | None, dict[str, MetricResult]]:
    """Pick the latest period (annual first) and one result per metric there.

    The latest annual period wins when period types are known; without
    them the latest period wins. Within the period an annual result
    beats a quarterly one for the same metric. Periods are never mixed.
    """
    if not results:
        return None, {}
    periods = sorted({result.period_end for result in results}, reverse=True)
    chosen = periods[0]
    if period_type_of is not None:
        for period in periods:
            if any(
                result.period_end == period and period_type_of(result) == "annual"
                for result in results
            ):
                chosen = period
                break
    by_metric: dict[str, MetricResult] = {}
    for result in results:
        if result.period_end != chosen:
            continue
        existing = by_metric.get(result.metric_id)
        if existing is None:
            by_metric[result.metric_id] = result
        elif (
            period_type_of is not None
            and period_type_of(existing) != "annual"
            and period_type_of(result) == "annual"
        ):
            by_metric[result.metric_id] = result
    return chosen, by_metric


def build_company_summary(
    results: list[MetricResult],
    findings: list[RiskFinding],
    language: str = "en",
    period_type_of: Callable[[MetricResult], str | None] | None = None,
) -> SummaryDraft:
    """Build the plain summary draft from verified results and findings.

    Only computed headline figures from the chosen period are shown,
    each as a number statement citing its own Evidence. Triggered
    findings are evaluative statements in plain words; checks that
    were not judged (limits not set yet, or data missing) are stated
    honestly in one plain line each, never as a verdict. With nothing
    computed and no findings the draft is empty and the caller shows
    its not-available text.
    """
    lang = language if language in _TEXT else "en"
    text = _TEXT[lang]
    period, by_metric = _choose_period(results, period_type_of)
    computed = {
        metric_id: result
        for metric_id, result in by_metric.items()
        if result.status == "computed" and result.value is not None
    }
    headline_ids = [metric_id for _group, ids in _GROUPS for metric_id in ids]
    shown = [metric_id for metric_id in headline_ids if metric_id in computed]
    if not shown and not findings:
        return SummaryDraft(statements=[], evidence=[], findings=[])

    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    if period is not None and shown:
        annual = period_type_of is not None and any(
            period_type_of(computed[metric_id]) == "annual" for metric_id in shown
        )
        intro = text["intro_year" if annual else "intro_period"]
        statements.append(
            ExplanationStatement(kind="plain", text=intro.format(date=plain_date(period, lang)))
        )
    for group, metric_ids in _GROUPS:
        group_shown = [metric_id for metric_id in metric_ids if metric_id in computed]
        if not group_shown:
            continue
        statements.append(ExplanationStatement(kind="plain", text=text[group]))
        for metric_id in group_shown:
            result = computed[metric_id]
            if result.value is None:  # filtered above; fail closed, never guess
                continue
            index = len(evidence)
            evidence.append(result.evidence)
            sentence = _METRIC_SENTENCES[lang][metric_id].format(
                value=format_metric_value(metric_id, result.unit, result.value, lang)
            )
            statements.append(
                ExplanationStatement(
                    kind="number",
                    text=sentence,
                    value=result.evidence.result,
                    evidence_index=index,
                )
            )

    price_missing = any(
        metric_id in _PRICE_METRICS
        and metric_id in by_metric
        and by_metric[metric_id].status != "computed"
        and "price" in by_metric[metric_id].reason.lower()
        for metric_id in _PRICE_METRICS
    )
    if price_missing:
        statements.append(ExplanationStatement(kind="plain", text=text["price_missing"]))
    unavailable = [
        metric_id
        for metric_id in headline_ids
        if metric_id in by_metric
        and by_metric[metric_id].status != "computed"
        and metric_id not in _PRICE_METRICS
    ]
    if unavailable:
        statements.append(ExplanationStatement(kind="plain", text=text["some_unavailable"]))

    if findings:
        finding_periods = {finding.period_end for finding in findings}
        if period is not None and finding_periods != {period} and len(finding_periods) == 1:
            lead = text["risk_period"].format(date=plain_date(next(iter(finding_periods)), lang))
        else:
            lead = text["risk"]
        statements.append(ExplanationStatement(kind="plain", text=lead))
        triggered = [finding for finding in findings if finding.triggered]
        for finding in triggered:
            evidence.append(finding.evidence)
            statements.append(
                ExplanationStatement(
                    kind="evaluative",
                    text=finding_sentence(lang, finding),
                    finding_id=finding.finding_id,
                    label=finding.label,
                )
            )
        not_judged = {_not_judged_kind(finding) for finding in findings if not finding.triggered}
        if "limits" in not_judged:
            statements.append(
                ExplanationStatement(kind="plain", text=text["risk_not_judged_limits"])
            )
        if "data" in not_judged:
            statements.append(ExplanationStatement(kind="plain", text=text["risk_not_judged_data"]))
        if not triggered and not not_judged - {None}:
            statements.append(ExplanationStatement(kind="plain", text=text["risk_none"]))
    return SummaryDraft(statements=statements, evidence=evidence, findings=list(findings))
