# m3_analysis — growth formulas (MET-001, MET-002; catalogue, Graham and Dodd).

from decimal import Decimal

from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide,
    require_input,
    require_prior_input,
)


def calculate_revenue_growth(inputs: FormulaInputs) -> Decimal:
    """Revenue growth: (revenue this period - revenue last period) / revenue last period."""
    revenue = require_input(inputs.current, "revenue", inputs.metric_id)
    revenue_last = require_prior_input(inputs.prior, "revenue", inputs.metric_id)
    return divide(
        revenue - revenue_last,
        revenue_last,
        metric_id=inputs.metric_id,
        denominator_name="revenue last period",
    )


def calculate_net_income_growth(inputs: FormulaInputs) -> Decimal:
    """Net income growth: (net income this period - net income last period)
    divided by net income last period."""
    net_income = require_input(inputs.current, "net_income", inputs.metric_id)
    net_income_last = require_prior_input(inputs.prior, "net_income", inputs.metric_id)
    return divide(
        net_income - net_income_last,
        net_income_last,
        metric_id=inputs.metric_id,
        denominator_name="net income last period",
    )
