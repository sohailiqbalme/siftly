# m3_analysis — liquidity formulas (MET-009, MET-010; catalogue, Graham and Dodd).
"""Liquidity conventions (RM-06): current liabilities must be positive;
negative current assets/inventory are corrupt magnitudes and fail
closed. No inventory reported in either period is not_applicable (the
company carries no stock); reported before but missing now is
insufficient_data. Financials are not excluded by config: banks that
report no current assets/liabilities land in insufficient_data honestly.
"""

from decimal import Decimal

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide_positive,
    require_input,
    require_non_negative,
)


def calculate_current_ratio(inputs: FormulaInputs) -> Decimal:
    """Current ratio: current assets / current liabilities."""
    current_assets = require_non_negative(
        require_input(inputs.current, "current_assets", inputs.metric_id),
        metric_id=inputs.metric_id,
        item_name="current_assets",
    )
    current_liabilities = require_input(inputs.current, "current_liabilities", inputs.metric_id)
    return divide_positive(
        current_assets,
        current_liabilities,
        metric_id=inputs.metric_id,
        denominator_name="current liabilities",
    )


def calculate_quick_ratio(inputs: FormulaInputs) -> Decimal:
    """Quick ratio: (current assets - inventory) / current liabilities."""
    current_assets = require_non_negative(
        require_input(inputs.current, "current_assets", inputs.metric_id),
        metric_id=inputs.metric_id,
        item_name="current_assets",
    )
    current_liabilities = require_input(inputs.current, "current_liabilities", inputs.metric_id)
    inventory = inputs.current.get("inventory")
    if inventory is None:
        prior_inventory = inputs.prior.get("inventory") if inputs.prior is not None else None
        if prior_inventory is None:
            raise MetricUnavailable(
                "not_applicable",
                f"quick ratio does not apply: no inventory reported for {inputs.metric_id}",
            )
        raise MetricUnavailable(
            "insufficient_data", f"missing input 'inventory' for {inputs.metric_id}"
        )
    require_non_negative(inventory, metric_id=inputs.metric_id, item_name="inventory")
    return divide_positive(
        current_assets - inventory,
        current_liabilities,
        metric_id=inputs.metric_id,
        denominator_name="current liabilities",
    )
