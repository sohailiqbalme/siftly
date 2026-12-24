# m3_analysis — growth formulas (MET-001, MET-002; catalogue, Graham and Dodd).
"""Growth conventions (RM-06, AUD-009/011): the prior period must be the
immediately consecutive period of the same duration (the engine withholds
a non-consecutive prior and names the gap); a zero or negative prior base
is insufficient_data because the sign flips (a narrowing loss would read
as negative growth). Quarterly growth is quarter-on-quarter, annual is
year-on-year; the comparison kind is recorded in Evidence by the engine.
"""

from decimal import Decimal

from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide_positive,
    require_input,
    require_prior_input,
)


def calculate_revenue_growth(inputs: FormulaInputs) -> Decimal:
    """Revenue growth: (revenue this period - revenue last period) / revenue last period."""
    revenue = require_input(inputs.current, "revenue", inputs.metric_id)
    revenue_last = require_prior_input(
        inputs.prior, "revenue", inputs.metric_id, gap_reason=inputs.prior_gap_reason
    )
    return divide_positive(
        revenue - revenue_last,
        revenue_last,
        metric_id=inputs.metric_id,
        denominator_name="revenue last period",
    )


def calculate_net_income_growth(inputs: FormulaInputs) -> Decimal:
    """Net income growth vs the consecutive prior period.

    A prior loss (or zero) base is insufficient_data: (current - prior)
    / prior sign-flips when the prior is negative, so loss-narrowing
    and loss-to-profit turns have no meaningful percentage growth.
    """
    net_income = require_input(inputs.current, "net_income", inputs.metric_id)
    net_income_last = require_prior_input(
        inputs.prior, "net_income", inputs.metric_id, gap_reason=inputs.prior_gap_reason
    )
    return divide_positive(
        net_income - net_income_last,
        net_income_last,
        metric_id=inputs.metric_id,
        denominator_name="net income last period",
    )
