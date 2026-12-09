# m5_peers — shared synthetic TEST inputs for peer-comparison unit tests (FR-8).
"""One made-up target company and its peers, labelled "TEST": illustrative
numbers, not real companies. Every peer value is a plain number chosen to
make the median, range and position hand-checkable."""

from datetime import UTC, date, datetime
from decimal import Decimal

from app.contracts.canonical import Company
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.modules.m5_peers.domain.inputs import PeerMetricInput, PeerMetricInputs

TARGET_ID = "comp-target"
PERIOD_END = date(2024, 9, 30)
PRICE_DATE = date(2024, 9, 27)


def make_company(company_id: str, *, sector: str = "Technology", fiscal_month: int = 9) -> Company:
    """Build one synthetic TEST company."""
    return Company(
        company_id=company_id,
        name=f"Test {company_id}",
        sector=sector,
        market_code="US",
        fiscal_year_end_month=fiscal_month,
        external_ids={"ticker": "TEST"},
    )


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
    company_id: str = TARGET_ID,
    period_end: date = PERIOD_END,
    status: str = "computed",
    reason: str = "",
) -> MetricResult:
    """Build one synthetic TEST MetricResult (computed, or unavailable)."""
    return MetricResult(
        metric_id=metric_id,
        name=f"Test {metric_id}",
        company_id=company_id,
        period_end=period_end,
        status=status,  # type: ignore[arg-type]
        value=value,
        reason=reason,
        version="1.0.0",
        evidence=_evidence(metric_id, str(value) if value is not None else status),
    )


def make_peer(
    company_id: str,
    value: Decimal | None,
    *,
    metric_id: str = "MET-005",
    period_end: date = PERIOD_END,
    status: str = "computed",
    reason: str = "",
    fiscal_month: int = 9,
    price_date: date | None = PRICE_DATE,
) -> PeerMetricInput:
    """Build one synthetic TEST peer with its matched metric result."""
    return PeerMetricInput(
        company=make_company(company_id, fiscal_month=fiscal_month),
        ticker=f"TEST-{company_id[-1]}",
        result=make_metric(
            metric_id,
            value,
            company_id=company_id,
            period_end=period_end,
            status=status,
            reason=reason,
        ),
        price_date=price_date,
    )


def make_inputs(
    target_value: Decimal | None,
    peer_values: list[Decimal | None],
    *,
    metric_id: str = "MET-005",
    target_status: str = "computed",
    target_reason: str = "",
    peer_statuses: list[str] | None = None,
    peer_period_ends: list[date] | None = None,
    peer_fiscal_months: list[int] | None = None,
    peer_price_dates: list[date | None] | None = None,
    target_price_date: date | None = PRICE_DATE,
) -> PeerMetricInputs:
    """Build one synthetic TEST metric-comparison bundle."""
    statuses = peer_statuses or ["computed"] * len(peer_values)
    ends = peer_period_ends or [PERIOD_END] * len(peer_values)
    months = peer_fiscal_months or [9] * len(peer_values)
    price_dates = peer_price_dates or [PRICE_DATE] * len(peer_values)
    peers = tuple(
        make_peer(
            f"comp-peer-{index + 1}",
            value,
            metric_id=metric_id,
            period_end=ends[index],
            status=statuses[index],
            reason=f"{metric_id} is {statuses[index]}" if statuses[index] != "computed" else "",
            fiscal_month=months[index],
            price_date=price_dates[index],
        )
        for index, value in enumerate(peer_values)
    )
    return PeerMetricInputs(
        metric_id=metric_id,
        name=f"Test {metric_id}",
        target_company=make_company(TARGET_ID),
        target_result=make_metric(
            metric_id,
            target_value,
            status=target_status,
            reason=target_reason,
        ),
        target_price_date=target_price_date,
        peers=peers,
    )
