# m3_analysis — named-model formulas (MET-024 to MET-026; Piotroski, Altman, Sloan).

from decimal import Decimal

from app.modules.m3_analysis.domain.efficiency import calculate_asset_turnover
from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    average_value,
    divide,
    require_input,
    require_prior_input,
    require_share_price,
    working_capital,
)
from app.modules.m3_analysis.domain.liquidity import calculate_current_ratio
from app.modules.m3_analysis.domain.profitability import (
    calculate_gross_margin,
    calculate_return_on_assets,
)


def _prior_inputs(inputs: FormulaInputs) -> FormulaInputs:
    """Shift one period back so a formula can be evaluated on the prior period."""
    if inputs.prior is None or inputs.prior2 is None:
        raise MetricUnavailable(
            "insufficient_data",
            f"Piotroski F-Score needs three periods for {inputs.metric_id}",
        )
    return FormulaInputs(
        metric_id=inputs.metric_id,
        current=inputs.prior,
        prior=inputs.prior2,
        prior2=None,
        share_price=None,
        sector=inputs.sector,
    )


def calculate_piotroski_f_score(inputs: FormulaInputs) -> Decimal:
    """Piotroski F-Score: sum of 9 yes/no signals, each 1 point if true, 0 if false."""
    metric_id = inputs.metric_id
    net_income = require_input(inputs.current, "net_income", metric_id)
    operating_cash_flow = require_input(inputs.current, "operating_cash_flow", metric_id)
    long_term_debt = require_input(inputs.current, "long_term_debt", metric_id)
    long_term_debt_last = require_prior_input(inputs.prior, "long_term_debt", metric_id)
    shares = require_input(inputs.current, "shares_outstanding", metric_id)
    shares_last = require_prior_input(inputs.prior, "shares_outstanding", metric_id)

    return_on_assets = calculate_return_on_assets(inputs)
    prior_inputs = _prior_inputs(inputs)
    return_on_assets_last = calculate_return_on_assets(prior_inputs)
    current_ratio = calculate_current_ratio(inputs)
    current_ratio_last = calculate_current_ratio(prior_inputs)
    gross_margin = calculate_gross_margin(inputs)
    gross_margin_last = calculate_gross_margin(prior_inputs)
    asset_turnover = calculate_asset_turnover(inputs)
    asset_turnover_last = calculate_asset_turnover(prior_inputs)

    signals = (
        return_on_assets > Decimal("0"),
        operating_cash_flow > Decimal("0"),
        return_on_assets > return_on_assets_last,
        operating_cash_flow > net_income,
        long_term_debt < long_term_debt_last,
        current_ratio > current_ratio_last,
        shares <= shares_last,
        gross_margin > gross_margin_last,
        asset_turnover > asset_turnover_last,
    )
    return Decimal(sum(1 for signal in signals if signal))


def calculate_altman_z_score(inputs: FormulaInputs) -> Decimal:
    """Altman Z-Score: 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5."""
    metric_id = inputs.metric_id
    total_assets = require_input(inputs.current, "total_assets", metric_id)
    equity = require_input(inputs.current, "shareholders_equity", metric_id)
    total_liabilities = total_assets - equity
    retained_earnings = require_input(inputs.current, "retained_earnings", metric_id)
    operating_income = require_input(inputs.current, "operating_income", metric_id)
    revenue = require_input(inputs.current, "revenue", metric_id)
    share_price = require_share_price(inputs)
    shares = require_input(inputs.current, "shares_outstanding", metric_id)
    market_value_of_equity = share_price * shares

    x1 = divide(
        working_capital(inputs.current, metric_id),
        total_assets,
        metric_id=metric_id,
        denominator_name="total assets",
    )
    x2 = divide(
        retained_earnings,
        total_assets,
        metric_id=metric_id,
        denominator_name="total assets",
    )
    x3 = divide(
        operating_income,
        total_assets,
        metric_id=metric_id,
        denominator_name="total assets",
    )
    x4 = divide(
        market_value_of_equity,
        total_liabilities,
        metric_id=metric_id,
        denominator_name="total liabilities",
    )
    x5 = divide(revenue, total_assets, metric_id=metric_id, denominator_name="total assets")
    return (
        Decimal("1.2") * x1
        + Decimal("1.4") * x2
        + Decimal("3.3") * x3
        + Decimal("0.6") * x4
        + Decimal("1.0") * x5
    )


def calculate_sloan_accrual_ratio(inputs: FormulaInputs) -> Decimal:
    """Sloan accrual ratio: (net income - operating cash flow) / average total assets."""
    metric_id = inputs.metric_id
    net_income = require_input(inputs.current, "net_income", metric_id)
    operating_cash_flow = require_input(inputs.current, "operating_cash_flow", metric_id)
    total_assets = require_input(inputs.current, "total_assets", metric_id)
    total_assets_last = require_prior_input(inputs.prior, "total_assets", metric_id)
    return divide(
        net_income - operating_cash_flow,
        average_value(total_assets, total_assets_last),
        metric_id=metric_id,
        denominator_name="average total assets",
    )
