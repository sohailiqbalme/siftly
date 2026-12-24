# m4_risk — shared synthetic TEST inputs for risk-rule unit tests (FR-5).
"""One made-up company, labelled "TEST": illustrative numbers, not a real
company. Threshold-set cases build their ThresholdSet here only — the real
the shipped config values are exercised separately."""

from datetime import UTC, date, datetime
from decimal import Decimal

from app.contracts.canonical import DataQualityReport, FinancialStatement
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.thresholds import ThresholdSet

COMPANY_ID = "comp-test"
PERIOD_END = date(2024, 9, 30)
PRIOR_END = date(2023, 9, 30)
PRIOR2_END = date(2022, 9, 30)

# Latest-period metric values for the synthetic TEST company.
EXAMPLE_METRICS: dict[str, Decimal] = {
    "MET-003": Decimal("0.40"),
    "MET-004": Decimal("0.20"),
    "MET-005": Decimal("0.12"),
    "MET-009": Decimal("2"),
    "MET-010": Decimal("1.4"),
    "MET-011": Decimal("0.667"),
    "MET-013": Decimal("10"),
    "MET-015": Decimal("120"),
    "MET-016": Decimal("0.12"),
}

# Margin history, oldest first: rising, so RULE-005 does not fire by default.
EXAMPLE_MARGIN_HISTORY: dict[str, tuple[Decimal, Decimal, Decimal]] = {
    "MET-003": (Decimal("0.35"), Decimal("0.38"), Decimal("0.40")),
    "MET-004": (Decimal("0.15"), Decimal("0.18"), Decimal("0.20")),
}

EXAMPLE_CURRENT_ITEMS: dict[str, Decimal] = {
    "revenue": Decimal("1000"),
    "net_income": Decimal("120"),
    "operating_cash_flow": Decimal("180"),
    "trade_receivables": Decimal("120"),
}

EXAMPLE_PRIOR_ITEMS: dict[str, Decimal] = {
    "revenue": Decimal("900"),
    "net_income": Decimal("100"),
    "operating_cash_flow": Decimal("160"),
    "trade_receivables": Decimal("100"),
}

THRESHOLD_VERSION = "0.1.0-provisional"


def null_thresholds() -> ThresholdSet:
    """A test-only null set: every threshold unset (not_configured legs)."""
    return ThresholdSet(version=THRESHOLD_VERSION)


def set_thresholds(**overrides: Decimal | int) -> ThresholdSet:
    """A test-only threshold set: values live in the test, never in config."""
    return ThresholdSet(version="0.1.0-test", **overrides)  # type: ignore[arg-type]


def _evidence(metric_id: str, result: str) -> Evidence:
    """One Evidence record for a synthetic TEST metric result."""
    return Evidence(
        source="SEC_EDGAR",
        filing_or_field="accn-2024",
        formula=f"{metric_id} test value",
        inputs={},
        timestamp=datetime(2024, 10, 15, tzinfo=UTC),
        version="1.0.0",
        result=result,
        output_label="system_calculated",
    )


def make_metric(
    metric_id: str,
    value: Decimal | None,
    *,
    period_end: date = PERIOD_END,
    status: str = "computed",
    reason: str = "",
) -> MetricResult:
    """Build one synthetic TEST MetricResult (computed, or unavailable)."""
    return MetricResult(
        metric_id=metric_id,
        name=f"Test {metric_id}",
        company_id=COMPANY_ID,
        period_end=period_end,
        status=status,  # type: ignore[arg-type]
        value=value,
        reason=reason,
        version="1.0.0",
        evidence=_evidence(metric_id, str(value) if value is not None else status),
    )


def make_statement(
    period_end: date, items: dict[str, Decimal], *, statement_id: str
) -> FinancialStatement:
    """Build one synthetic TEST validated statement."""
    return FinancialStatement(
        statement_id=statement_id,
        company_id=COMPANY_ID,
        filing_type="10-K",
        period_end=period_end,
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=f"accn-{statement_id}",
        filed_at=datetime(period_end.year, 10, 15, tzinfo=UTC),
        items=dict(items),
    )


def make_inputs(
    *,
    metrics: dict[str, MetricResult] | None = None,
    metric_history: dict[str, tuple[MetricResult, ...]] | None = None,
    current_items: dict[str, Decimal] | None = None,
    prior_items: dict[str, Decimal] | None = None,
    thresholds: ThresholdSet | None = None,
    validation_report: DataQualityReport | None = None,
) -> RuleInputs:
    """Build RuleInputs from the synthetic TEST company, with overrides."""
    built_metrics = (
        {mid: make_metric(mid, value) for mid, value in EXAMPLE_METRICS.items()}
        if metrics is None
        else metrics
    )
    ends = (PRIOR2_END, PRIOR_END, PERIOD_END)
    built_history: dict[str, tuple[MetricResult, ...]] = {}
    for metric_id, values in EXAMPLE_MARGIN_HISTORY.items():
        built_history[metric_id] = tuple(
            make_metric(metric_id, value, period_end=end) for value, end in zip(values, ends)
        )
    if metric_history is not None:
        built_history.update(metric_history)
    return RuleInputs(
        company_id=COMPANY_ID,
        period_end=PERIOD_END,
        metrics=built_metrics,
        metric_history=built_history,
        current_statement=make_statement(
            PERIOD_END,
            dict(EXAMPLE_CURRENT_ITEMS if current_items is None else current_items),
            statement_id="stmt-2024",
        ),
        prior_statement=make_statement(
            PRIOR_END,
            dict(EXAMPLE_PRIOR_ITEMS if prior_items is None else prior_items),
            statement_id="stmt-2023",
        ),
        validation_report=validation_report,
        thresholds=null_thresholds() if thresholds is None else thresholds,
    )
