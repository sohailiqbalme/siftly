# m5_peers — professional peer view calculations (Phase 05).
"""Pure professional-view arithmetic: common-size, trends, CAGR.

Deterministic Decimal arithmetic over validated inputs only. No metric
is calculated here (M3 owns metrics); common-size divides a reported
statement line by its reported base line, and CAGR annualises a metric
series that M3 already computed. Period identities are never mixed:
one trend is one (period_type, duration_kind, unit, formula_version),
so annual, quarterly and cumulative/TTM-like spans stay separate.
Negative or zero bases never produce a share or a CAGR — the row says
why instead of showing a misleading number.
"""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from app.contracts.canonical import FinancialStatement
from app.contracts.metrics import MetricResult
from app.contracts.peers import (
    CommonSizeRow,
    CompanyCommonSize,
    MetricTrend,
)

# Professional metric groups (config/metrics.yaml groups, restated as
# the professional view's plain headings). Exposure has no stored
# company-level source: it stays an empty group with a note upstream.
METRIC_GROUPS: dict[str, list[str]] = {
    "margins_profitability": ["MET-003", "MET-004", "MET-005", "MET-006", "MET-007", "MET-008"],
    "cash_flow": ["MET-014", "MET-015", "MET-016"],
    "efficiency": ["MET-017", "MET-018", "MET-019"],
    "liquidity": ["MET-009", "MET-010"],
    "leverage_solvency": ["MET-011", "MET-012", "MET-013"],
    "growth": ["MET-001", "MET-002"],
    "dividends": ["MET-023"],
    "valuation": ["MET-020", "MET-021", "MET-022", "MET-023"],
    "earnings_quality": ["MET-024", "MET-026"],
    "exposure": [],
}

# Income-statement lines share revenue as base; balance-sheet lines
# share total assets. A line whose base is absent/non-positive is
# listed not_available, never divided by a guessed base.
_REVENUE_BASE_ITEMS = (
    "revenue",
    "gross_profit",
    "operating_income",
    "net_income",
    "cost_of_goods_sold",
    "operating_cash_flow",
    "capital_expenditure",
)
_ASSET_BASE_ITEMS = (
    "total_assets",
    "current_assets",
    "current_liabilities",
    "shareholders_equity",
    "cash_and_equivalents",
    "inventory",
    "trade_receivables",
    "short_term_debt",
    "long_term_debt",
)


def common_size(statement: FinancialStatement | None, company_id: str) -> CompanyCommonSize:
    """Common-size rows for one statement, or honest unavailability."""
    if statement is None:
        return CompanyCommonSize(
            company_id=company_id,
            status="not_available",
            reason="no validated statement in the selected period range",
        )
    rows: list[CommonSizeRow] = []
    excluded: list[str] = []
    for base_item, items in (
        ("revenue", _REVENUE_BASE_ITEMS),
        ("total_assets", _ASSET_BASE_ITEMS),
    ):
        base_value = statement.items.get(base_item)
        for item in items:
            value = statement.items.get(item)
            if value is None:
                excluded.append(item)
                rows.append(
                    CommonSizeRow(
                        item=item,
                        base_item=base_item,
                        base_value=base_value,
                        status="not_available",
                        reason=f"{item} is not reported in this statement",
                    )
                )
            elif base_value is None:
                excluded.append(item)
                rows.append(
                    CommonSizeRow(
                        item=item,
                        value=value,
                        base_item=base_item,
                        status="not_available",
                        reason=f"base line {base_item} is not reported",
                    )
                )
            elif base_value <= 0:
                excluded.append(item)
                rows.append(
                    CommonSizeRow(
                        item=item,
                        value=value,
                        base_item=base_item,
                        base_value=base_value,
                        status="not_available",
                        reason=(
                            f"base line {base_item} is not positive ({base_value}); "
                            "a share of a negative or zero base is not meaningful"
                        ),
                    )
                )
            else:
                rows.append(
                    CommonSizeRow(
                        item=item,
                        value=value,
                        base_item=base_item,
                        base_value=base_value,
                        share=value / base_value,
                        status="computed",
                    )
                )
    return CompanyCommonSize(
        company_id=company_id,
        period_end=statement.period_end,
        period_type=statement.period_type,
        currency=statement.currency,
        statement_version=statement.version,
        status="available",
        rows=rows,
        excluded_items=sorted(set(excluded)),
    )


def _cagr(periods: list[date], values: list[Decimal | None]) -> tuple[Decimal | None, str]:
    """CAGR over computed endpoints, or (None, reason). Never guessed."""
    computed = [(p, v) for p, v in zip(periods, values, strict=True) if v is not None]
    if len(computed) < 2:
        return None, "CAGR needs at least two computed periods"
    (start_period, start), (end_period, end) = computed[0], computed[-1]
    years = Decimal((end_period - start_period).days) / Decimal("365.25")
    if years <= 0:
        return None, "CAGR needs a positive time span between periods"
    if start <= 0 or end <= 0:
        return None, (
            "CAGR is not meaningful from or to a negative or zero value; "
            "the period values themselves are shown instead"
        )
    # Decimal power with a fractional exponent is context-rounded;
    # quantise to the documented storage scale for display stability.
    ratio = end / start
    cagr = ratio ** (Decimal(1) / years) - Decimal(1)
    return cagr.quantize(Decimal("0.000000000001")), ""


def metric_trends(
    company_id: str,
    results: Sequence[MetricResult],
    *,
    metric_ids: Sequence[str] | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
) -> list[MetricTrend]:
    """Trends grouped by full period identity; identities never mix.

    Custom period bounds filter period ends inclusively. A period
    inside the span with an unavailable result stays in the series as
    a null and is listed in `missing_periods` — gaps are shown, not
    interpolated.
    """
    wanted = set(metric_ids) if metric_ids else None
    groups: dict[tuple[str, str | None, str | None, str, str], list[MetricResult]] = {}
    for result in results:
        if wanted is not None and result.metric_id not in wanted:
            continue
        if period_start is not None and result.period_end < period_start:
            continue
        if period_end is not None and result.period_end > period_end:
            continue
        key = (
            result.metric_id,
            result.period_type,
            result.duration_kind,
            result.unit,
            result.version,
        )
        groups.setdefault(key, []).append(result)

    trends: list[MetricTrend] = []
    for (metric_id, period_type, duration_kind, unit, version), rows in sorted(
        groups.items(), key=lambda item: (item[0][0], item[0][1] or "", item[0][2] or "")
    ):
        # One row per period end: a duplicate identity/period keeps the
        # last supplied row deterministically (restated reading).
        by_period: dict[date, MetricResult] = {}
        for row in sorted(rows, key=lambda r: r.period_end):
            by_period[row.period_end] = row
        periods = sorted(by_period)
        values: list[Decimal | None] = [
            by_period[p].value if by_period[p].status == "computed" else None for p in periods
        ]
        cagr, cagr_reason = _cagr(periods, values)
        trends.append(
            MetricTrend(
                company_id=company_id,
                metric_id=metric_id,
                name=by_period[periods[-1]].name if periods else metric_id,
                unit=unit,
                period_type=period_type,
                duration_kind=duration_kind,
                formula_version=version,
                periods=periods,
                values=values,
                cagr=cagr,
                cagr_reason=cagr_reason,
                missing_periods=[p for p, v in zip(periods, values, strict=True) if v is None],
            )
        )
    return trends
