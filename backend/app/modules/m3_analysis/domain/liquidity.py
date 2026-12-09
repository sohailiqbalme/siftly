# m3_analysis — liquidity formulas (MET-009, MET-010; catalogue, Graham and Dodd).

from decimal import Decimal

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide,
    require_input,
)


def calculate_current_ratio(inputs: FormulaInputs) -> Decimal:
    """Current ratio: current assets / current liabilities."""
    current_assets = require_input(inputs.current, "current_assets", inputs.metric_id)
    current_liabilities = require_input(inputs.current, "current_liabilities", inputs.metric_id)
    return divide(
        current_assets,
        current_liabilities,
        metric_id=inputs.metric_id,
        denominator_name="current liabilities",
    )


def calculate_quick_ratio(inputs: FormulaInputs) -> Decimal:
    """Quick ratio: (current assets - inventory) / current liabilities."""
    current_assets = require_input(inputs.current, "current_assets", inputs.metric_id)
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
    return divide(
        current_assets - inventory,
        current_liabilities,
        metric_id=inputs.metric_id,
        denominator_name="current liabilities",
    )
