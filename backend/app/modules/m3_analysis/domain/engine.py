# m3_analysis — engine: run all 26 formulas over validated statements (FR-4).

from collections.abc import Sequence

from app.contracts.canonical import Company, FinancialStatement, PriceBar
from app.contracts.metrics import MetricResult
from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    latest_close_on_or_before_sorted_diagnosed,
)
from app.modules.m3_analysis.domain.outcome import (
    build_computed_result,
    build_unavailable_result,
)
from app.modules.m3_analysis.domain.registry import metric_definitions
from app.modules.m3_analysis.domain.trends import attach_trend


def calculate_company_metrics(
    company: Company,
    statements: Sequence[FinancialStatement],
    price_bars: Sequence[PriceBar],
) -> list[MetricResult]:
    """Calculate every catalogue metric for every statement period, with trends.

    Inputs must already be validated (the caller loads them through
    `m2_validation/api.py`); this engine never reads the database. Periods are
    compared only with the previous period of the same `period_type`, so annual
    and quarterly filings never mix. One failed formula never aborts the run.
    """
    definitions = metric_definitions()
    ordered_statements = sorted(
        statements, key=lambda stmt: (stmt.period_end, stmt.filed_at, stmt.statement_id)
    )
    # One ascending sort of the price bars for the whole run; each statement
    # then binary-searches it instead of copying + scanning the list again.
    ordered_bars = tuple(sorted(price_bars, key=lambda bar: bar.trade_date))
    groups: dict[str, list[FinancialStatement]] = {}
    for stmt in ordered_statements:
        groups.setdefault(stmt.period_type, []).append(stmt)

    results: list[MetricResult] = []
    for period_type in sorted(groups):
        group = groups[period_type]
        previous_by_metric: dict[str, MetricResult] = {}
        for index, stmt in enumerate(group):
            prior = group[index - 1] if index >= 1 else None
            prior2 = group[index - 2] if index >= 2 else None
            # Diagnosed lookup: when no validated bar is usable, the
            # reason travels into the price formulas so each
            # price-dependent figure says exactly why it is Not
            # available instead of one generic missing-input line.
            share_price, price_unavailable_reason = latest_close_on_or_before_sorted_diagnosed(
                ordered_bars, stmt.period_end
            )
            for definition in definitions:
                if company.sector in definition.exclude_sectors:
                    result = build_unavailable_result(
                        definition,
                        stmt,
                        "not_applicable",
                        f"{definition.name} does not apply to the {company.sector} sector.",
                        stmt.items,
                        prior.items if prior is not None else None,
                        share_price,
                        stmt.item_sources,
                        prior.item_sources if prior is not None else None,
                    )
                else:
                    formula_inputs = FormulaInputs(
                        metric_id=definition.metric_id,
                        current=stmt.items,
                        prior=prior.items if prior is not None else None,
                        prior2=prior2.items if prior2 is not None else None,
                        share_price=share_price,
                        sector=company.sector,
                        price_unavailable_reason=price_unavailable_reason,
                    )
                    try:
                        value = definition.calculate(formula_inputs)
                    except MetricUnavailable as exc:
                        result = build_unavailable_result(
                            definition,
                            stmt,
                            exc.status,
                            exc.reason,
                            stmt.items,
                            prior.items if prior is not None else None,
                            share_price,
                            stmt.item_sources,
                            prior.item_sources if prior is not None else None,
                        )
                    else:
                        result = build_computed_result(
                            definition,
                            stmt,
                            value,
                            stmt.items,
                            prior.items if prior is not None else None,
                            share_price,
                            stmt.item_sources,
                            prior.item_sources if prior is not None else None,
                        )
                result = attach_trend(result, previous_by_metric.get(definition.metric_id))
                previous_by_metric[definition.metric_id] = result
                results.append(result)
    return results
