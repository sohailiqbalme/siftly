# m3_analysis — efficiency formulas (MET-017 to MET-019; catalogue, Graham and Dodd).
"""Efficiency conventions (RM-06): average balance-sheet bases must be
positive; revenue/COGS numerators must be non-negative magnitudes. No
inventory/receivables in either period is not_applicable; one-sided
reporting is insufficient_data. Quarterly turnover is a quarterly rate
(not annualised) and trends only against quarterly results.
"""

from decimal import Decimal

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    average_value,
    divide_positive,
    require_input,
    require_non_negative,
    require_prior_input,
)


def calculate_asset_turnover(inputs: FormulaInputs) -> Decimal:
    """Asset turnover: revenue / average total assets."""
    revenue = require_non_negative(
        require_input(inputs.current, "revenue", inputs.metric_id),
        metric_id=inputs.metric_id,
        item_name="revenue",
    )
    total_assets = require_input(inputs.current, "total_assets", inputs.metric_id)
    total_assets_last = require_prior_input(
        inputs.prior, "total_assets", inputs.metric_id, gap_reason=inputs.prior_gap_reason
    )
    return divide_positive(
        revenue,
        average_value(total_assets, total_assets_last),
        metric_id=inputs.metric_id,
        denominator_name="average total assets",
    )


def _average_reported_item(inputs: FormulaInputs, key: str, label: str) -> Decimal:
    """Average of a balance-sheet item, or not_applicable when the company reports none."""
    current_value = inputs.current.get(key)
    prior_value = inputs.prior.get(key) if inputs.prior is not None else None
    if current_value is None and prior_value is None:
        raise MetricUnavailable(
            "not_applicable",
            f"{label} does not apply: no {key} reported for {inputs.metric_id}",
        )
    if current_value is None or prior_value is None:
        raise MetricUnavailable(
            "insufficient_data", f"missing input '{key}' for {inputs.metric_id}"
        )
    require_non_negative(current_value, metric_id=inputs.metric_id, item_name=key)
    require_non_negative(prior_value, metric_id=inputs.metric_id, item_name=key)
    return average_value(current_value, prior_value)


def calculate_inventory_turnover(inputs: FormulaInputs) -> Decimal:
    """Inventory turnover: cost of goods sold / average inventory."""
    cost_of_goods_sold = require_non_negative(
        require_input(inputs.current, "cost_of_goods_sold", inputs.metric_id),
        metric_id=inputs.metric_id,
        item_name="cost_of_goods_sold",
    )
    average_inventory = _average_reported_item(inputs, "inventory", "inventory turnover")
    return divide_positive(
        cost_of_goods_sold,
        average_inventory,
        metric_id=inputs.metric_id,
        denominator_name="average inventory",
    )


def calculate_receivables_turnover(inputs: FormulaInputs) -> Decimal:
    """Receivables turnover: revenue / average trade receivables."""
    revenue = require_non_negative(
        require_input(inputs.current, "revenue", inputs.metric_id),
        metric_id=inputs.metric_id,
        item_name="revenue",
    )
    average_receivables = _average_reported_item(
        inputs, "trade_receivables", "receivables turnover"
    )
    return divide_positive(
        revenue,
        average_receivables,
        metric_id=inputs.metric_id,
        denominator_name="average trade receivables",
    )
