# m3_analysis — valuation formulas (MET-020 to MET-023; catalogue, Graham and Dodd).
"""Valuation conventions (RM-06, AUD-011): a multiple needs a positive
price and a positive per-share/EBITDA base. Negative EPS, negative book
value per share, non-positive EBITDA or non-positive enterprise value
are insufficient_data with the reason named — a negative multiple is
not a cheaper company. Dividend yield of zero (no dividend) computes
as zero. Quarterly EPS/EBITDA are quarterly bases (not annualised);
the duration is recorded on the result and never trended vs annual.
"""

from decimal import Decimal

from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    divide_positive,
    require_input,
    require_share_price,
    resolve_dividends_per_share,
    resolve_interest_bearing_debt,
)


def calculate_price_to_earnings(inputs: FormulaInputs) -> Decimal:
    """Price-to-earnings (P/E): share price / earnings per share."""
    share_price = require_share_price(inputs)
    net_income = require_input(inputs.current, "net_income", inputs.metric_id)
    shares = require_input(inputs.current, "shares_outstanding", inputs.metric_id)
    earnings_per_share = divide_positive(
        net_income, shares, metric_id=inputs.metric_id, denominator_name="shares outstanding"
    )
    return divide_positive(
        share_price,
        earnings_per_share,
        metric_id=inputs.metric_id,
        denominator_name="earnings per share",
    )


def calculate_price_to_book(inputs: FormulaInputs) -> Decimal:
    """Price-to-book (P/B): share price / book value per share."""
    share_price = require_share_price(inputs)
    equity = require_input(inputs.current, "shareholders_equity", inputs.metric_id)
    shares = require_input(inputs.current, "shares_outstanding", inputs.metric_id)
    book_value_per_share = divide_positive(
        equity, shares, metric_id=inputs.metric_id, denominator_name="shares outstanding"
    )
    return divide_positive(
        share_price,
        book_value_per_share,
        metric_id=inputs.metric_id,
        denominator_name="book value per share",
    )


def calculate_ev_to_ebitda(inputs: FormulaInputs) -> Decimal:
    """EV/EBITDA: enterprise value / EBITDA (same-duration EBIT + D&A)."""
    share_price = require_share_price(inputs)
    shares = require_input(inputs.current, "shares_outstanding", inputs.metric_id)
    if shares <= Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data",
            f"denominator 'shares outstanding' is not positive ({shares}) for {inputs.metric_id}",
        )
    debt = resolve_interest_bearing_debt(inputs.current, inputs.metric_id)
    cash = require_input(inputs.current, "cash_and_equivalents", inputs.metric_id)
    enterprise_value = share_price * shares + debt - cash
    if enterprise_value <= Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data",
            f"enterprise value is not positive ({enterprise_value}) for "
            f"{inputs.metric_id}, so EV/EBITDA is not meaningful",
        )
    operating_income = require_input(inputs.current, "operating_income", inputs.metric_id)
    if (
        "depreciation_and_amortisation" in inputs.current
        or "depreciation_amortization" not in inputs.current
    ):
        depreciation = require_input(
            inputs.current, "depreciation_and_amortisation", inputs.metric_id
        )
    else:
        depreciation = inputs.current["depreciation_amortization"]
    ebitda = operating_income + depreciation
    return divide_positive(
        enterprise_value, ebitda, metric_id=inputs.metric_id, denominator_name="EBITDA"
    )


def calculate_dividend_yield(inputs: FormulaInputs) -> Decimal:
    """Dividend yield: dividend per share / share price."""
    share_price = require_share_price(inputs)
    dividends_per_share = resolve_dividends_per_share(inputs.current, inputs.metric_id)
    return divide_positive(
        dividends_per_share,
        share_price,
        metric_id=inputs.metric_id,
        denominator_name="share price",
    )
