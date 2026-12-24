# m3_analysis — profitability formulas (MET-003 to MET-008; catalogue, Graham and Dodd).
"""Profitability conventions (RM-06, AUD-011): margins need positive
revenue (a negative numerator — a loss — stays computed); ROE/ROA need a
positive average equity/assets base (negative average equity with a loss
would otherwise report positive ROE); ROIC needs positive invested
capital and an effective tax rate inside [0, 1], never clamped. ROIC
uses ending invested capital (equity + interest-bearing debt) as the
catalogue defines it; that adaptation vs average capital is documented
in docs/04-specs/formulas.md.
"""

from decimal import Decimal

from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    average_value,
    divide_positive,
    require_input,
    require_prior_input,
    resolve_interest_bearing_debt,
    resolve_tax_rate,
)


def _margin(inputs: FormulaInputs, item: str) -> Decimal:
    numerator = require_input(inputs.current, item, inputs.metric_id)
    revenue = require_input(inputs.current, "revenue", inputs.metric_id)
    return divide_positive(
        numerator, revenue, metric_id=inputs.metric_id, denominator_name="revenue"
    )


def calculate_gross_margin(inputs: FormulaInputs) -> Decimal:
    """Gross margin: gross profit / revenue (reported gross profit only, D9(b))."""
    return _margin(inputs, "gross_profit")


def calculate_operating_margin(inputs: FormulaInputs) -> Decimal:
    """Operating margin: operating income (EBIT) / revenue."""
    return _margin(inputs, "operating_income")


def calculate_net_margin(inputs: FormulaInputs) -> Decimal:
    """Net margin: net income / revenue."""
    return _margin(inputs, "net_income")


def calculate_return_on_equity(inputs: FormulaInputs) -> Decimal:
    """Return on equity (ROE): net income / average shareholders' equity."""
    net_income = require_input(inputs.current, "net_income", inputs.metric_id)
    equity = require_input(inputs.current, "shareholders_equity", inputs.metric_id)
    equity_last = require_prior_input(
        inputs.prior,
        "shareholders_equity",
        inputs.metric_id,
        gap_reason=inputs.prior_gap_reason,
    )
    return divide_positive(
        net_income,
        average_value(equity, equity_last),
        metric_id=inputs.metric_id,
        denominator_name="average shareholders' equity",
    )


def calculate_return_on_assets(inputs: FormulaInputs) -> Decimal:
    """Return on assets (ROA): net income / average total assets."""
    net_income = require_input(inputs.current, "net_income", inputs.metric_id)
    total_assets = require_input(inputs.current, "total_assets", inputs.metric_id)
    total_assets_last = require_prior_input(
        inputs.prior, "total_assets", inputs.metric_id, gap_reason=inputs.prior_gap_reason
    )
    return divide_positive(
        net_income,
        average_value(total_assets, total_assets_last),
        metric_id=inputs.metric_id,
        denominator_name="average total assets",
    )


def calculate_return_on_invested_capital(inputs: FormulaInputs) -> Decimal:
    """Return on invested capital (ROIC): NOPAT / invested capital."""
    operating_income = require_input(inputs.current, "operating_income", inputs.metric_id)
    tax_rate = resolve_tax_rate(inputs.current, inputs.metric_id)
    nopat = operating_income * (Decimal("1") - tax_rate)
    equity = require_input(inputs.current, "shareholders_equity", inputs.metric_id)
    debt = resolve_interest_bearing_debt(inputs.current, inputs.metric_id)
    return divide_positive(
        nopat,
        equity + debt,
        metric_id=inputs.metric_id,
        denominator_name="invested capital",
    )
