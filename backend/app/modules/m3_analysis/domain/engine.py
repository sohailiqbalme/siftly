# m3_analysis — engine: run all 26 formulas over validated statements (FR-4).
"""Period discipline (RM-06, AUD-007/009): annual and quarterly groups
never mix; a prior period is used only when it is the immediately
consecutive period of the same type (a missing intervening period breaks
growth, averages and named-model chains with an explicit gap reason);
cumulative year-to-date flows are derived to standalone quarters or the
dependent metric is insufficient_data. Trends attach only across
consecutive periods of the same duration kind.
"""

from collections.abc import Sequence
from datetime import date

from app.contracts.canonical import Company, FinancialStatement, PriceBar, filing_family
from app.contracts.metrics import MetricResult
from app.modules.m3_analysis.domain.durations import (
    METRIC_FLOW_INPUTS,
    EffectiveStatement,
    resolve_statement_durations,
)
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
from app.modules.m3_analysis.domain.trends import attach_trend, is_consecutive


def _gap_reason(
    current: FinancialStatement,
    candidate: FinancialStatement | None,
    *,
    label: str,
) -> str | None:
    """Why `candidate` is not a usable consecutive prior, or None when it is."""
    if candidate is None:
        return f"missing {label} statement: no earlier {current.period_type} period is stored"
    if is_consecutive(candidate.period_end, current.period_end, current.period_type):
        return None
    return (
        f"missing intervening {current.period_type} period between "
        f"{candidate.period_end.isoformat()} and {current.period_end.isoformat()}: "
        "periods are not consecutive, so no period-over-period comparison "
        "is made across the gap"
    )


def _duration_evidence(
    effective: EffectiveStatement,
    prior: EffectiveStatement | None,
    *,
    comparison: str,
) -> dict[str, str]:
    """Evidence lines naming each flow duration and any derivation."""
    lines: dict[str, str] = {
        "period_type": effective.statement.period_type,
        "comparison": comparison,
        "duration_kind": ("annual" if effective.statement.period_type == "annual" else "quarterly"),
    }
    for item, duration in sorted(effective.durations.items()):
        lines[f"current.{item}_duration"] = (
            f"{duration.kind}"
            + (
                f" {duration.period_start} to {duration.period_end}"
                if duration.period_start is not None
                else ""
            )
            + (" (derived standalone)" if duration.derived else "")
        )
    for item, derivation in sorted(effective.derivations.items()):
        lines[f"current.{item}_derivation"] = derivation
    if prior is not None:
        lines["prior_period_end"] = prior.statement.period_end.isoformat()
        for item, derivation in sorted(prior.derivations.items()):
            lines[f"prior.{item}_derivation"] = derivation
    return lines


def _unresolved_flow_reason(metric_id: str, effective: EffectiveStatement) -> str | None:
    """Duration reason when a required flow could not become standalone."""
    required = METRIC_FLOW_INPUTS.get(metric_id, ())
    unresolved = [item for item in required if item in effective.unresolved]
    if not unresolved:
        return None
    # MET-023 has two numerator routes; one standalone route is enough.
    if metric_id == "MET-023" and (
        "dividends_per_share" in effective.items or "dividends_paid" in effective.items
    ):
        return None
    return "; ".join(effective.unresolved[item] for item in unresolved)


def calculate_company_metrics(
    company: Company,
    statements: Sequence[FinancialStatement],
    price_bars: Sequence[PriceBar],
) -> list[MetricResult]:
    """Calculate every catalogue metric for every statement period, with trends.

    Inputs must already be validated (the caller loads them through
    `m2_validation/api.py`); this engine never reads the database. One
    failed formula never aborts the run.
    """
    definitions = metric_definitions()
    # Restatements/amendments arrive as versioned rows for one lineage;
    # only the latest version filed for a period may feed a run, so a
    # superseded original never double-counts beside its amendment.
    # (Point-in-time cutoff selection happens at load; see M2 repository.)
    latest_by_lineage: dict[tuple[str, str, str, date, str], FinancialStatement] = {}
    for stmt in statements:
        key = (
            stmt.company_id,
            filing_family(stmt.filing_type),
            stmt.period_type,
            stmt.period_end,
            stmt.provider,
        )
        existing = latest_by_lineage.get(key)
        if existing is None or (stmt.version, stmt.filed_at, stmt.statement_id) >= (
            existing.version,
            existing.filed_at,
            existing.statement_id,
        ):
            latest_by_lineage[key] = stmt
    ordered_statements = sorted(
        latest_by_lineage.values(),
        key=lambda stmt: (stmt.period_end, stmt.filed_at, stmt.statement_id),
    )
    # Duration resolution sees every lineage-selected statement, so a
    # Q3 cumulative can subtract the Q2 cumulative predecessor.
    effective_by_id = {
        stmt.statement_id: resolve_statement_durations(stmt, ordered_statements)
        for stmt in ordered_statements
    }
    ordered_bars = tuple(sorted(price_bars, key=lambda bar: bar.trade_date))
    groups: dict[str, list[FinancialStatement]] = {}
    for stmt in ordered_statements:
        groups.setdefault(stmt.period_type, []).append(stmt)

    results: list[MetricResult] = []
    for period_type in sorted(groups):
        group = groups[period_type]
        previous_by_metric: dict[str, MetricResult] = {}
        comparison = "year_on_year" if period_type == "annual" else "quarter_on_quarter"
        for index, stmt in enumerate(group):
            effective = effective_by_id[stmt.statement_id]
            prior_stmt = group[index - 1] if index >= 1 else None
            prior_gap = _gap_reason(stmt, prior_stmt, label="prior-period")
            prior = (
                effective_by_id[prior_stmt.statement_id]
                if prior_stmt is not None and prior_gap is None
                else None
            )
            prior2_stmt = group[index - 2] if index >= 2 else None
            prior2_gap: str | None = None
            if prior is None:
                prior2_gap = prior_gap
            elif prior_stmt is not None:
                prior2_gap = _gap_reason(prior_stmt, prior2_stmt, label="prior-prior-period")
            prior2 = (
                effective_by_id[prior2_stmt.statement_id]
                if prior2_stmt is not None and prior is not None and prior2_gap is None
                else None
            )
            share_price, price_unavailable_reason = latest_close_on_or_before_sorted_diagnosed(
                ordered_bars, stmt.period_end
            )
            extra = _duration_evidence(effective, prior, comparison=comparison)
            if prior_gap is not None and prior_stmt is not None:
                extra["prior_gap"] = prior_gap
            for definition in definitions:
                prior_items = prior.items if prior is not None else None
                prior_sources = prior.statement.item_sources if prior is not None else None
                if company.sector in definition.exclude_sectors:
                    result = build_unavailable_result(
                        definition,
                        stmt,
                        "not_applicable",
                        f"{definition.name} does not apply to the {company.sector} sector.",
                        effective.items,
                        prior_items,
                        share_price,
                        stmt.item_sources,
                        prior_sources,
                        extra,
                    )
                elif duration_reason := _unresolved_flow_reason(definition.metric_id, effective):
                    result = build_unavailable_result(
                        definition,
                        stmt,
                        "insufficient_data",
                        duration_reason,
                        effective.items,
                        prior_items,
                        share_price,
                        stmt.item_sources,
                        prior_sources,
                        extra,
                    )
                else:
                    formula_inputs = FormulaInputs(
                        metric_id=definition.metric_id,
                        current=effective.items,
                        prior=prior_items,
                        prior2=prior2.items if prior2 is not None else None,
                        share_price=share_price,
                        sector=company.sector,
                        price_unavailable_reason=price_unavailable_reason,
                        period_type=period_type,
                        prior_gap_reason=prior_gap,
                        prior2_gap_reason=prior2_gap,
                    )
                    try:
                        value = definition.calculate(formula_inputs)
                    except MetricUnavailable as exc:
                        result = build_unavailable_result(
                            definition,
                            stmt,
                            exc.status,
                            exc.reason,
                            effective.items,
                            prior_items,
                            share_price,
                            stmt.item_sources,
                            prior_sources,
                            extra,
                        )
                    else:
                        result = build_computed_result(
                            definition,
                            stmt,
                            value,
                            effective.items,
                            prior_items,
                            share_price,
                            stmt.item_sources,
                            prior_sources,
                            extra,
                        )
                # Trend only across a consecutive prior period; a gap
                # breaks the chain instead of bridging it (AUD-009).
                trend_previous = previous_by_metric.get(definition.metric_id)
                if prior is None:
                    trend_previous = None
                result = attach_trend(result, trend_previous)
                previous_by_metric[definition.metric_id] = result
                results.append(result)
    return results
