# m3_analysis — shared input lookup and resolution for the formula functions.

from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.contracts.canonical import PriceBar
from app.modules.m3_analysis.domain.errors import MetricUnavailable


@dataclass(frozen=True)
class FormulaInputs:
    """Everything one formula may need: current and prior statement items plus price."""

    metric_id: str
    current: Mapping[str, Decimal]
    prior: Mapping[str, Decimal] | None
    prior2: Mapping[str, Decimal] | None
    share_price: Decimal | None
    sector: str


def require_input(items: Mapping[str, Decimal], key: str, metric_id: str) -> Decimal:
    """Return a required statement item or fail closed naming the missing input."""
    value = items.get(key)
    if value is None:
        raise MetricUnavailable("insufficient_data", f"missing input '{key}' for {metric_id}")
    return value


def optional_input(items: Mapping[str, Decimal], key: str) -> Decimal | None:
    """Return a statement item when present, else None."""
    return items.get(key)


def require_prior_input(prior: Mapping[str, Decimal] | None, key: str, metric_id: str) -> Decimal:
    """Return a required prior-period item or fail closed naming it."""
    if prior is None:
        raise MetricUnavailable(
            "insufficient_data", f"missing prior-period statement for {metric_id}"
        )
    return require_input(prior, key, metric_id)


def average_value(current: Decimal, prior_value: Decimal) -> Decimal:
    """Average of this period and last period (catalogue rule)."""
    return (current + prior_value) / Decimal("2")


def divide(
    numerator: Decimal, denominator: Decimal, *, metric_id: str, denominator_name: str
) -> Decimal:
    """Divide, failing closed on a zero denominator instead of guessing."""
    if denominator == Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data", f"denominator '{denominator_name}' is zero for {metric_id}"
        )
    return numerator / denominator


def resolve_interest_bearing_debt(items: Mapping[str, Decimal], metric_id: str) -> Decimal:
    """Interest-bearing debt: the item itself, else long-term + short-term debt."""
    direct = items.get("interest_bearing_debt")
    if direct is not None:
        return direct
    long_term = items.get("long_term_debt")
    short_term = items.get("short_term_debt")
    if long_term is not None and short_term is not None:
        return long_term + short_term
    raise MetricUnavailable(
        "insufficient_data",
        f"missing input 'interest_bearing_debt' (or long_term_debt + short_term_debt) "
        f"for {metric_id}",
    )


def resolve_tax_rate(items: Mapping[str, Decimal], metric_id: str) -> Decimal:
    """Tax rate: the item itself, else income tax expense / pre-tax income."""
    direct = items.get("tax_rate")
    if direct is not None:
        return direct
    tax_expense = items.get("income_tax_expense")
    pre_tax_income = items.get("pre_tax_income")
    if tax_expense is None or pre_tax_income is None:
        raise MetricUnavailable(
            "insufficient_data",
            f"missing input 'tax_rate' (or income_tax_expense / pre_tax_income) for {metric_id}",
        )
    if pre_tax_income == Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data", f"denominator 'pre_tax_income' is zero for {metric_id}"
        )
    return tax_expense / pre_tax_income


def require_share_price(inputs: "FormulaInputs") -> Decimal:
    """Return the stored share price or fail closed when no price bar exists."""
    if inputs.share_price is None:
        raise MetricUnavailable(
            "insufficient_data",
            f"missing input 'share_price' (no stored price bar) for {inputs.metric_id}",
        )
    return inputs.share_price


def latest_close_on_or_before(price_bars: tuple[PriceBar, ...], period_end: date) -> Decimal | None:
    """Latest stored close on or before `period_end`; None when no bar exists.

    Bars need not arrive sorted: the latest bar is picked by trade_date,
    never by list position.
    """
    eligible = [bar for bar in price_bars if bar.trade_date <= period_end]
    if not eligible:
        return None
    return max(eligible, key=lambda bar: bar.trade_date).close


def latest_close_on_or_before_sorted(
    sorted_bars: tuple[PriceBar, ...], period_end: date
) -> Decimal | None:
    """Latest stored close on or before `period_end`, binary-searched.

    `sorted_bars` must already be sorted ascending by trade_date (one sort
    per engine run, not one copy + scan per statement).
    """
    index = bisect_right(sorted_bars, period_end, key=lambda bar: bar.trade_date)
    if index == 0:
        return None
    return sorted_bars[index - 1].close


def resolve_dividends_per_share(items: Mapping[str, Decimal], metric_id: str) -> Decimal:
    """Dividend per share: the item itself, else dividends paid / shares outstanding."""
    direct = items.get("dividends_per_share")
    if direct is not None:
        return direct
    dividends_paid = items.get("dividends_paid")
    shares = items.get("shares_outstanding")
    if dividends_paid is None or shares is None:
        raise MetricUnavailable(
            "insufficient_data",
            f"missing input 'dividends_per_share' (or dividends_paid / "
            f"shares_outstanding) for {metric_id}",
        )
    if shares == Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data", f"denominator 'shares_outstanding' is zero for {metric_id}"
        )
    return dividends_paid / shares


def working_capital(items: Mapping[str, Decimal], metric_id: str) -> Decimal:
    """Working capital: current assets minus current liabilities."""
    current_assets = require_input(items, "current_assets", metric_id)
    current_liabilities = require_input(items, "current_liabilities", metric_id)
    return current_assets - current_liabilities
