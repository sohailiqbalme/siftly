# m3_analysis — leverage formulas (MET-011 to MET-013; catalogue, Graham and Dodd).
"""Leverage conventions (RM-06, AUD-011): debt is a non-negative
magnitude; equity/total assets must be positive (negative equity makes
D/E negative and would falsely pass a maximum check — RULE-003 judges
negative equity directly from the statement); interest expense must be
positive (a net-interest-income credit inverts coverage), while negative
EBIT coverage stays computed because it is meaningful.
"""

from decimal import Decimal

from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide_positive,
    require_input,
    resolve_interest_bearing_debt,
)


def calculate_debt_to_equity(inputs: FormulaInputs) -> Decimal:
    """Debt-to-equity: interest-bearing debt / shareholders' equity."""
    debt = resolve_interest_bearing_debt(inputs.current, inputs.metric_id)
    equity = require_input(inputs.current, "shareholders_equity", inputs.metric_id)
    return divide_positive(
        debt, equity, metric_id=inputs.metric_id, denominator_name="shareholders' equity"
    )


def calculate_debt_to_assets(inputs: FormulaInputs) -> Decimal:
    """Debt-to-assets: interest-bearing debt / total assets."""
    debt = resolve_interest_bearing_debt(inputs.current, inputs.metric_id)
    total_assets = require_input(inputs.current, "total_assets", inputs.metric_id)
    return divide_positive(
        debt, total_assets, metric_id=inputs.metric_id, denominator_name="total assets"
    )


def calculate_interest_coverage(inputs: FormulaInputs) -> Decimal:
    """Interest coverage: operating income (EBIT) / interest expense."""
    operating_income = require_input(inputs.current, "operating_income", inputs.metric_id)
    interest_expense = require_input(inputs.current, "interest_expense", inputs.metric_id)
    return divide_positive(
        operating_income,
        interest_expense,
        metric_id=inputs.metric_id,
        denominator_name="interest expense",
    )
