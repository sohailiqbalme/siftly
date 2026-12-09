# m3_analysis — leverage formulas (MET-011 to MET-013; catalogue, Graham and Dodd).

from decimal import Decimal

from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide,
    require_input,
    resolve_interest_bearing_debt,
)


def calculate_debt_to_equity(inputs: FormulaInputs) -> Decimal:
    """Debt-to-equity: interest-bearing debt / shareholders' equity."""
    debt = resolve_interest_bearing_debt(inputs.current, inputs.metric_id)
    equity = require_input(inputs.current, "shareholders_equity", inputs.metric_id)
    return divide(debt, equity, metric_id=inputs.metric_id, denominator_name="shareholders' equity")


def calculate_debt_to_assets(inputs: FormulaInputs) -> Decimal:
    """Debt-to-assets: interest-bearing debt / total assets."""
    debt = resolve_interest_bearing_debt(inputs.current, inputs.metric_id)
    total_assets = require_input(inputs.current, "total_assets", inputs.metric_id)
    return divide(debt, total_assets, metric_id=inputs.metric_id, denominator_name="total assets")


def calculate_interest_coverage(inputs: FormulaInputs) -> Decimal:
    """Interest coverage: operating income (EBIT) / interest expense."""
    operating_income = require_input(inputs.current, "operating_income", inputs.metric_id)
    interest_expense = require_input(inputs.current, "interest_expense", inputs.metric_id)
    return divide(
        operating_income,
        interest_expense,
        metric_id=inputs.metric_id,
        denominator_name="interest expense",
    )
