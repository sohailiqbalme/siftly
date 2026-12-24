# m3_analysis — cash flow formulas (MET-014 to MET-016; catalogue, SEC guide).
"""Cash-flow conventions (RM-06, AUD-007): the engine hands these
formulas standalone-period flows only — a year-to-date cumulative value
is derived to a standalone quarter first or the metric is
insufficient_data, so FCF margin never divides YTD FCF by quarterly
revenue. Capex is a positive outflow magnitude; OCF/FCF may be negative.
"""

from decimal import Decimal

from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide_positive,
    require_input,
    require_non_negative,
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
    require_non_negative(
        capital_expenditure, metric_id=inputs.metric_id, item_name="capital_expenditure"
    )
    return operating_cash_flow - capital_expenditure


def calculate_free_cash_flow_margin(inputs: FormulaInputs) -> Decimal:
    """Free cash flow margin: free cash flow / revenue (same duration)."""
    free_cash_flow = calculate_free_cash_flow(inputs)
    revenue = require_input(inputs.current, "revenue", inputs.metric_id)
    return divide_positive(
        free_cash_flow, revenue, metric_id=inputs.metric_id, denominator_name="revenue"
    )
