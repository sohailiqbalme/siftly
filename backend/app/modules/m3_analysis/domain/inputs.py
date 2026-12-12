# m3_analysis — shared input lookup and resolution for the formula functions.

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache

from app.contracts.canonical import PriceBar
from app.core.config import load_domain_config
from app.modules.m3_analysis.domain.errors import MetricUnavailable

# Metrics whose formula consumes the share price (valuation + Altman).
PRICE_METRIC_IDS = frozenset({"MET-020", "MET-021", "MET-022", "MET-023", "MET-025"})
# Test-only bars never feed a price metric.
_EXCLUDED_PROVIDERS = frozenset({"FAKE_TEST_PROVIDER"})
_DEFAULT_MAX_CLOSE_AGE_DAYS = 45
_DEFAULT_PROVIDER_PRECEDENCE = ("twelve_data", "massive")


@dataclass(frozen=True)
class PriceProvenance:
    """Where a share price came from: provider, trade date, currency, basis."""

    provider: str
    trade_date: date
    currency: str
    adjustment: str | None = None
    retrieved_at: datetime | None = None
    exchange_mic: str | None = None
    market_code: str | None = None


class PricedClose(Decimal):
    """A Decimal close carrying its PriceProvenance.

    Behaves exactly as a Decimal in formulas; outcome.py reads the
    provenance back off it for the Evidence record and the
    price/statement currency compatibility check.
    """

    provenance: PriceProvenance

    def __new__(cls, value: Decimal, provenance: PriceProvenance) -> "PricedClose":
        instance = super().__new__(cls, value)
        instance.provenance = provenance
        return instance


@dataclass(frozen=True)
class FormulaInputs:
    """Everything one formula may need: current and prior statement items plus price."""

    metric_id: str
    current: Mapping[str, Decimal]
    prior: Mapping[str, Decimal] | None
    prior2: Mapping[str, Decimal] | None
    share_price: Decimal | None
    sector: str
    price_provenance: PriceProvenance | None = None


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


@lru_cache(maxsize=1)
def _price_policy_values() -> tuple[int, tuple[str, ...]]:
    """(max close age days, provider precedence) from config/providers.yaml."""
    try:
        config = load_domain_config("providers.yaml")
    except (FileNotFoundError, ValueError):
        return _DEFAULT_MAX_CLOSE_AGE_DAYS, _DEFAULT_PROVIDER_PRECEDENCE
    price_cfg = config.get("price")
    if not isinstance(price_cfg, Mapping):
        return _DEFAULT_MAX_CLOSE_AGE_DAYS, _DEFAULT_PROVIDER_PRECEDENCE
    max_age = price_cfg.get("metric_max_close_age_days")
    max_age_days = (
        max_age
        if isinstance(max_age, int) and not isinstance(max_age, bool) and 1 <= max_age <= 3650
        else _DEFAULT_MAX_CLOSE_AGE_DAYS
    )
    raw_precedence = price_cfg.get("provider_precedence")
    precedence = (
        tuple(item.strip() for item in raw_precedence if isinstance(item, str) and item.strip())
        if isinstance(raw_precedence, list)
        else ()
    )
    return max_age_days, precedence or _DEFAULT_PROVIDER_PRECEDENCE


def _provenance_of(bar: PriceBar) -> PriceProvenance:
    return PriceProvenance(
        provider=bar.provider,
        trade_date=bar.trade_date,
        currency=bar.currency,
        adjustment=bar.adjustment,
        retrieved_at=bar.retrieved_at,
        exchange_mic=bar.exchange_mic,
        market_code=bar.market_code,
    )


def resolve_latest_close(
    price_bars: Sequence[PriceBar],
    period_end: date,
    *,
    statement_currency: str | None = None,
    max_age_days: int | None = None,
    provider_precedence: Sequence[str] | None = None,
) -> PricedClose | None:
    """Latest usable close on/before `period_end`, with provenance, or None.

    Fail-closed rules: fake-provider and zero/invalid bars are excluded;
    the close must sit inside the freshness window ending at period_end
    (config metric_max_close_age_days); when statement_currency is given
    the bar currency must match it; several providers on the latest date
    resolve by configured precedence, and conflicting closes with no
    precedence winner return None instead of guessing.
    """
    config_max_age, config_precedence = _price_policy_values()
    age_limit = max_age_days if max_age_days is not None else config_max_age
    precedence = (
        tuple(provider_precedence) if provider_precedence is not None else config_precedence
    )
    eligible = [
        bar
        for bar in price_bars
        if bar.trade_date <= period_end
        and (period_end - bar.trade_date).days <= age_limit
        and bar.provider not in _EXCLUDED_PROVIDERS
        and bar.close > 0
        and bar.open > 0
        and bar.high >= max(bar.open, bar.close)
        and bar.low <= min(bar.open, bar.close)
        and bar.low > 0
        and (statement_currency is None or bar.currency == statement_currency.strip().upper())
    ]
    if not eligible:
        return None
    latest_date = max(bar.trade_date for bar in eligible)
    candidates = [bar for bar in eligible if bar.trade_date == latest_date]

    def rank(bar: PriceBar) -> int:
        return precedence.index(bar.provider) if bar.provider in precedence else len(precedence)

    best_rank = min(rank(bar) for bar in candidates)
    winners = [bar for bar in candidates if rank(bar) == best_rank]
    closes = {bar.close for bar in winners}
    if len(closes) != 1:
        return None  # conflicting closes, no deterministic winner
    # Deterministic pick among identical closes: provider name, then ids.
    winner = sorted(winners, key=lambda bar: (bar.provider, bar.instrument_id))[0]
    return PricedClose(winner.close, _provenance_of(winner))


def latest_close_on_or_before(price_bars: tuple[PriceBar, ...], period_end: date) -> Decimal | None:
    """Latest stored close on or before `period_end`; None when no bar exists.

    Bars need not arrive sorted: the latest bar is picked by trade_date,
    never by list position. The returned Decimal carries price provenance
    (see PricedClose) for evidence building.
    """
    return resolve_latest_close(price_bars, period_end)


def latest_close_on_or_before_sorted(
    sorted_bars: tuple[PriceBar, ...], period_end: date
) -> Decimal | None:
    """Latest stored close on or before `period_end`, binary-searched.

    `sorted_bars` must already be sorted ascending by trade_date (one sort
    per engine run, not one copy + scan per statement). Only the tail up
    to period_end is examined by resolve_latest_close's freshness window.
    """
    index = bisect_right(sorted_bars, period_end, key=lambda bar: bar.trade_date)
    if index == 0:
        return None
    config_max_age, _precedence = _price_policy_values()
    # Bars older than the freshness window can never win; slice them off
    # with a second binary search instead of scanning the whole history.
    window_start = period_end - timedelta(days=config_max_age)
    start = bisect_right(
        sorted_bars, window_start - timedelta(days=1), key=lambda bar: bar.trade_date
    )
    return resolve_latest_close(sorted_bars[start:index], period_end)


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
