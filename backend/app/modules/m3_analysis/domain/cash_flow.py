# m3_analysis — cash flow formulas (MET-014 to MET-016; catalogue, SEC guide).

from decimal import Decimal

from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide,
    require_input,
)


def calculate_operating_cash_flow(inputs: FormulaInputs) -> Decimal:
    """Operating cash flow: reported figure from the cash flow statement, not calculated."""
    return require_input(inputs.current, "operating_cash_flow", inputs.metric_id)


def calculate_free_cash_flow(inputs: FormulaInputs) -> Decimal:
    """Free cash flow (FCF): operating cash flow - capital spending (capex)."""
    operating_cash_flow = require_input(inputs.current, "operating_cash_flow", inputs.metric_id)
    if "capital_expenditure" in inputs.current or "capex" not in inputs.current:
        capital_expenditure = require_input(inputs.current, "capital_expenditure", inputs.metric_id)
    else:
        capital_expenditure = inputs.current["capex"]
    return operating_cash_flow - capital_expenditure


def calculate_free_cash_flow_margin(inputs: FormulaInputs) -> Decimal:
    """Free cash flow margin: free cash flow / revenue."""
    free_cash_flow = calculate_free_cash_flow(inputs)
    revenue = require_input(inputs.current, "revenue", inputs.metric_id)
    return divide(free_cash_flow, revenue, metric_id=inputs.metric_id, denominator_name="revenue")
