"""Plain company summary tests: latest period, grouped, formatted, EN+UR.

The fixture is real-shaped (large-company magnitudes, two annual
periods, price metrics unavailable, one triggered divergence finding,
threshold checks not judged) but synthetic — illustrative numbers,
not a real company.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.contracts.metrics import MetricResult
from app.contracts.risk import RiskFinding
from app.modules.m7_explain_verify.domain.company_summary import build_company_summary
from app.modules.m7_explain_verify.domain.verifier import verify_statements
from tests.unit.m6_evidence.example_inputs import make_evidence, make_finding, make_metric

pytestmark = pytest.mark.unit

LATEST = date(2025, 9, 30)
PRIOR = date(2024, 9, 30)


def _metric(
    metric_id: str,
    value: str | None,
    unit: str,
    *,
    period_end: date = LATEST,
    reason: str = "",
) -> MetricResult:
    return make_metric(
        metric_id,
        Decimal(value) if value is not None else None,
        period_end=period_end,
        unit=unit,
        status="computed" if value is not None else "insufficient_data",
        reason=reason,
    )


def _results() -> list[MetricResult]:
    return [
        _metric("MET-001", "0.178000", "ratio"),
        _metric("MET-002", "-0.032000", "ratio"),
        _metric("MET-003", "0.678000", "ratio"),
        _metric("MET-005", "0.251000", "ratio"),
        _metric("MET-006", "1.452000", "ratio"),
        _metric("MET-014", "19300000000", "USD"),
        _metric("MET-015", "15000000000", "USD"),
        _metric("MET-016", "0.210000", "ratio"),
        _metric("MET-009", "1.220000", "x"),
        _metric("MET-011", "0.450000", "x"),
        _metric("MET-013", "8.500000", "x"),
        _metric("MET-017", "1.100000", "x"),
        _metric("MET-024", "8", "points"),
        _metric("MET-025", "2.851200", "points"),
        _metric(
            "MET-020",
            None,
            "x",
            reason="missing input 'share_price' (no stored price bar) for MET-020",
        ),
        _metric(
            "MET-023",
            None,
            "ratio",
            reason="missing input 'share_price' (no stored price bar) for MET-023",
        ),
        # Older period: must not be dumped into the summary.
        _metric("MET-001", "0.050000", "ratio", period_end=PRIOR),
        _metric("MET-005", "0.200000", "ratio", period_end=PRIOR),
    ]


def _findings() -> list[RiskFinding]:
    triggered = make_finding(
        "RULE-006", triggered=True, result="risk finding: rule fired"
    ).model_copy(update={"period_end": LATEST})
    not_judged = make_finding(
        "RULE-001", triggered=False, result="neutral observation: threshold not set"
    ).model_copy(
        update={
            "period_end": LATEST,
            "reason": (
                "Liquidity thresholds are not set (TODO(supervisor)), so no risk "
                "judgement was made."
            ),
        }
    )
    return [triggered, not_judged]


def test_summary_example_output_english() -> None:
    """The example summary: grouped plain sentences, formatted figures."""
    summary = build_company_summary(_results(), _findings(), "en")
    assert summary.text == (
        "Here is a plain summary of the latest figures, for the period ended "
        "30 September 2025. "
        "Growth. "
        "Revenue growth was +17.8% compared with the previous period. "
        "Net income growth was -3.2% compared with the previous period. "
        "Profit. "
        "Gross margin was 67.8%. "
        "Net margin was 25.1%. "
        "Return on equity was 145.2%. "
        "Cash. "
        "Operating cash flow was ≈ $19.3 billion. "
        "Free cash flow was ≈ $15.0 billion. "
        "Free cash flow margin was 21.0%. "
        "Debt and bills. "
        "Current assets were 1.22× current bills. "
        "Debt was 0.45× shareholders' equity. "
        "Operating profit covered interest costs 8.50×. "
        "Efficiency. "
        "Asset turnover was 1.10×. "
        "Overall scores. "
        "The Piotroski F-Score was 8 of 9. "
        "The Altman Z-Score was 2.85. "
        "Share-price figures are not available yet; no price source is connected. "
        "Risk checks. "
        "Profit rose while operating cash flow fell compared with the previous period. "
        "Some risk checks were not judged; their limits have not been set yet. "
        "The figures above are shown without that judgement."
    )


def test_summary_has_no_codes_internal_names_or_verdicts() -> None:
    text = build_company_summary(_results(), _findings(), "en").text
    for banned in (
        "MET-",
        "RULE-",
        "TODO",
        "supervisor",
        "share_price",
        "price_bars",
        "missing input",
        "1.159391",
        "0.178000",
        "safe",
        "unsafe",
        "good",
        "bad",
        "buy",
        "sell",
    ):
        assert banned not in text


def test_summary_statements_all_verify() -> None:
    """Every summary statement passes the claim verifier as built."""
    for language in ("en", "ur"):
        summary = build_company_summary(_results(), _findings(), language)
        checks = verify_statements(
            summary.statements, summary.evidence, summary.findings, list(summary.contexts)
        )
        assert all(check.supported for check in checks), [
            check.reason for check in checks if not check.supported
        ]


def test_summary_urdu() -> None:
    summary = build_company_summary(_results(), _findings(), "ur")
    assert "30 ستمبر 2025" in summary.text
    assert "+17.8%" in summary.text
    assert "≈ $19.3 ارب" in summary.text
    assert "9 میں سے 8" in summary.text
    assert "حصص کی قیمت کے اعداد ابھی دستیاب نہیں ہیں" in summary.text
    assert "MET-" not in summary.text
    assert "TODO" not in summary.text


def test_summary_annual_period_labelled_as_year() -> None:
    results = _results()
    annual = {id(result): "annual" for result in results}
    summary = build_company_summary(
        results, [], "en", period_type_of=lambda result: annual.get(id(result))
    )
    assert "for the year ended 30 September 2025" in summary.text


def test_summary_latest_annual_wins_over_later_quarter() -> None:
    """A later quarterly period does not replace the latest annual one."""
    annual_result = _metric("MET-005", "0.251000", "ratio", period_end=LATEST)
    quarterly_result = _metric("MET-005", "0.300000", "ratio", period_end=date(2025, 12, 31))
    types = {id(annual_result): "annual", id(quarterly_result): "quarterly"}
    summary = build_company_summary(
        [annual_result, quarterly_result],
        [],
        "en",
        period_type_of=lambda result: types.get(id(result)),
    )
    assert "Net margin was 25.1%." in summary.text
    assert "30.0%" not in summary.text


def test_summary_no_findings_raised_and_all_judged() -> None:
    finding = make_finding(
        "RULE-006", triggered=False, result="neutral observation: rule did not fire"
    )
    summary = build_company_summary(_results(), [finding], "en")
    assert "No risk check raised a finding for this period." in summary.text


def test_summary_empty_when_nothing_computed_or_found() -> None:
    summary = build_company_summary([], [], "en")
    assert summary.statements == []
    assert summary.text == ""


def test_summary_evidence_cites_only_shown_figures() -> None:
    summary = build_company_summary(_results(), _findings(), "en")
    number_statements = [s for s in summary.statements if s.kind == "number"]
    assert len(number_statements) == 14
    for statement in number_statements:
        assert statement.evidence_index is not None
        assert summary.evidence[statement.evidence_index].result == statement.value
    # Exact full values remain in the evidence records, unchanged.
    assert make_evidence(result="0.178000") in summary.evidence
