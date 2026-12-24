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
    # Why no usable share price exists, when share_price is None: a
    # plain reason from the latest-price diagnosis (no bar stored, bar
    # too old, bars failed validation, providers disagree, ...). The
    # price-dependent formulas surface it verbatim in their
    # not-available reason instead of one generic "missing" line.
    price_unavailable_reason: str | None = None
    # Statement period identity + why no consecutive prior exists (gap,
    # first period). Growth/average formulas surface the gap reason
    # instead of bridging a missing period (AUD-009).
    period_type: str = "annual"
    prior_gap_reason: str | None = None
    prior2_gap_reason: str | None = None


def require_input(items: Mapping[str, Decimal], key: str, metric_id: str) -> Decimal:
    """Return a required statement item or fail closed naming the missing input."""
    value = items.get(key)
    if value is None:
        raise MetricUnavailable("insufficient_data", f"missing input '{key}' for {metric_id}")
    return value


def optional_input(items: Mapping[str, Decimal], key: str) -> Decimal | None:
    """Return a statement item when present, else None."""
    return items.get(key)


def require_prior_input(
    prior: Mapping[str, Decimal] | None,
    key: str,
    metric_id: str,
    *,
    gap_reason: str | None = None,
) -> Decimal:
    """Return a required prior-period item or fail closed naming it.

    When the prior period is absent because of a gap in the filing
    sequence, the reason says so explicitly (AUD-009): a missing
    intervening period is never bridged as if consecutive.
    """
    if prior is None:
        reason = gap_reason or f"missing prior-period statement for {metric_id}"
        raise MetricUnavailable("insufficient_data", reason)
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


def divide_positive(
    numerator: Decimal, denominator: Decimal, *, metric_id: str, denominator_name: str
) -> Decimal:
    """Divide by a denominator that must be positive to mean anything.

    RM-06 convention (AUD-011): revenue, average assets/equity,
    current liabilities, equity, interest expense, shares, EPS, book
    value per share, EBITDA and similar bases at zero or below make
    the ratio sign-flip or invert its meaning (positive ROE on
    negative equity plus a loss, negative D/E passing a leverage
    check). Those cases are insufficient_data with the reason named,
    never a misleading signed multiple. A negative numerator stays
    computed where it is meaningful (loss margins, negative coverage).
    """
    if denominator <= Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data",
            f"denominator '{denominator_name}' is zero or negative "
            f"({denominator}) for {metric_id}, so the ratio is not meaningful",
        )
    return numerator / denominator


def require_non_negative(value: Decimal, *, metric_id: str, item_name: str) -> Decimal:
    """Return a magnitude item, failing closed when it is negative.

    Debt, capex, dividends paid, inventory and share counts are
    reported magnitudes; a negative value is corrupt or mis-mapped
    data, never abs()-ed into compliance.
    """
    if value < Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data",
            f"input '{item_name}' is negative ({value}) for {metric_id}, "
            "which is not a reported magnitude",
        )
    return value


def resolve_interest_bearing_debt(items: Mapping[str, Decimal], metric_id: str) -> Decimal:
    """Interest-bearing debt: the item itself, else long-term + short-term debt."""
    direct = items.get("interest_bearing_debt")
    if direct is not None:
        return require_non_negative(direct, metric_id=metric_id, item_name="interest_bearing_debt")
    long_term = items.get("long_term_debt")
    short_term = items.get("short_term_debt")
    if long_term is not None and short_term is not None:
        return require_non_negative(
            long_term, metric_id=metric_id, item_name="long_term_debt"
        ) + require_non_negative(short_term, metric_id=metric_id, item_name="short_term_debt")
    raise MetricUnavailable(
        "insufficient_data",
        f"missing input 'interest_bearing_debt' (or long_term_debt + short_term_debt) "
        f"for {metric_id}",
    )


def resolve_tax_rate(items: Mapping[str, Decimal], metric_id: str) -> Decimal:
    """Tax rate: the item itself, else income tax expense / pre-tax income.

    RM-06 convention (AUD-011): an effective rate outside [0, 1] — a
    tax benefit on a profit, tax above pre-tax income, or a rate
    derived from a pre-tax loss — does not produce a meaningful NOPAT.
    It is insufficient_data with the rate named, never silently
    clamped to 0 or 1.
    """
    direct = items.get("tax_rate")
    if direct is not None:
        rate = direct
    else:
        tax_expense = items.get("income_tax_expense")
        pre_tax_income = items.get("pre_tax_income")
        if tax_expense is None or pre_tax_income is None:
            raise MetricUnavailable(
                "insufficient_data",
                f"missing input 'tax_rate' (or income_tax_expense / pre_tax_income) "
                f"for {metric_id}",
            )
        if pre_tax_income <= Decimal("0"):
            raise MetricUnavailable(
                "insufficient_data",
                f"denominator 'pre_tax_income' is not positive ({pre_tax_income}) "
                f"for {metric_id}, so an effective tax rate is not meaningful",
            )
        rate = tax_expense / pre_tax_income
    if rate < Decimal("0") or rate > Decimal("1"):
        raise MetricUnavailable(
            "insufficient_data",
            f"effective tax rate {rate} is outside [0, 1] for {metric_id}; "
            "NOPAT is not meaningful and the rate is never clamped",
        )
    return rate


def require_share_price(inputs: "FormulaInputs") -> Decimal:
    """Return the stored share price or fail closed naming why none is usable.

    The diagnosed reason (see resolve_latest_close_diagnosed) says
    which case applies; without one the plain "no stored price bar"
    wording is kept, which is also the evidence-recompute case where
    the raw close is withheld on purpose (D99).
    """
    if inputs.share_price is None:
        reason = inputs.price_unavailable_reason or "no stored price bar"
        raise MetricUnavailable(
            "insufficient_data",
            f"missing input 'share_price' ({reason}) for {inputs.metric_id}",
        )
    if inputs.share_price <= Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data",
            f"share price is not positive ({inputs.share_price}) for {inputs.metric_id}",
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


def _bar_passes_price_validation(bar: PriceBar) -> bool:
    """True when a stored bar's OHLC values are positive and consistent."""
    return (
        bar.close > 0
        and bar.open > 0
        and bar.high >= max(bar.open, bar.close)
        and bar.low <= min(bar.open, bar.close)
        and bar.low > 0
    )


def resolve_latest_close_diagnosed(
    price_bars: Sequence[PriceBar],
    period_end: date,
    *,
    statement_currency: str | None = None,
    max_age_days: int | None = None,
    provider_precedence: Sequence[str] | None = None,
) -> tuple[PricedClose | None, str | None]:
    """Latest usable close on/before `period_end`, or (None, plain reason).

    Fail-closed rules: fake-provider and zero/invalid bars are excluded;
    the close must sit inside the freshness window ending at period_end
    (config metric_max_close_age_days); when statement_currency is given
    the bar currency must match it; several providers on the latest date
    resolve by configured precedence, and conflicting closes with no
    precedence winner return None instead of guessing.

    When no close is usable the reason names the exact case (nothing
    stored, only later bars, latest bar too old, bars in the window
    failed validation, wrong currency, providers disagree) so a
    price-dependent figure can say why it is Not available. Reasons
    carry dates and the configured window only, never a raw price
    (D99). Callers feed this validated bars only (m3 api loads them
    through m2_validation list_valid_price_bars); the checks here are
    the second, formula-side guard.
    """
    config_max_age, config_precedence = _price_policy_values()
    age_limit = max_age_days if max_age_days is not None else config_max_age
    precedence = (
        tuple(provider_precedence) if provider_precedence is not None else config_precedence
    )
    if not price_bars:
        return None, "no stored price bar for this company"
    on_or_before = [bar for bar in price_bars if bar.trade_date <= period_end]
    if not on_or_before:
        earliest = min(bar.trade_date for bar in price_bars)
        return None, (
            f"no stored price bar on or before the period end "
            f"{period_end.isoformat()}; the earliest stored bar is "
            f"{earliest.isoformat()}"
        )
    in_window = [bar for bar in on_or_before if (period_end - bar.trade_date).days <= age_limit]
    if not in_window:
        latest = max(bar.trade_date for bar in on_or_before)
        return None, (
            f"the latest stored price bar ({latest.isoformat()}) is more "
            f"than {age_limit} days before the period end "
            f"{period_end.isoformat()}, so it is too old to use"
        )
    wanted_currency = statement_currency.strip().upper() if statement_currency is not None else None
    eligible = [
        bar
        for bar in in_window
        if bar.provider not in _EXCLUDED_PROVIDERS
        and _bar_passes_price_validation(bar)
        and (wanted_currency is None or bar.currency == wanted_currency)
    ]
    if not eligible:
        if all(bar.provider in _EXCLUDED_PROVIDERS for bar in in_window):
            return None, "only test-only price bars are stored, which never feed a figure"
        if wanted_currency is not None and all(
            bar.currency != wanted_currency for bar in in_window
        ):
            return None, (f"stored price bars are not in the statement currency {wanted_currency}")
        return None, (
            "stored price bars in the window failed price validation "
            "(non-positive or inconsistent open/high/low/close)"
        )
    latest_date = max(bar.trade_date for bar in eligible)
    candidates = [bar for bar in eligible if bar.trade_date == latest_date]

    def rank(bar: PriceBar) -> int:
        return precedence.index(bar.provider) if bar.provider in precedence else len(precedence)

    best_rank = min(rank(bar) for bar in candidates)
    winners = [bar for bar in candidates if rank(bar) == best_rank]
    closes = {bar.close for bar in winners}
    if len(closes) != 1:
        return None, (
            f"stored price bars from different providers disagree on "
            f"{latest_date.isoformat()} and no configured provider "
            f"precedence resolves them"
        )
    # Deterministic pick among identical closes: provider name, then ids.
    winner = sorted(winners, key=lambda bar: (bar.provider, bar.instrument_id))[0]
    return PricedClose(winner.close, _provenance_of(winner)), None


def resolve_latest_close(
    price_bars: Sequence[PriceBar],
    period_end: date,
    *,
    statement_currency: str | None = None,
    max_age_days: int | None = None,
    provider_precedence: Sequence[str] | None = None,
) -> PricedClose | None:
    """Latest usable close on/before `period_end`, with provenance, or None.

    Same fail-closed rules as resolve_latest_close_diagnosed, without
    the not-available reason.
    """
    priced, _reason = resolve_latest_close_diagnosed(
        price_bars,
        period_end,
        statement_currency=statement_currency,
        max_age_days=max_age_days,
        provider_precedence=provider_precedence,
    )
    return priced


def latest_close_on_or_before(price_bars: tuple[PriceBar, ...], period_end: date) -> Decimal | None:
    """Latest stored close on or before `period_end`; None when no bar exists.

    Bars need not arrive sorted: the latest bar is picked by trade_date,
    never by list position. The returned Decimal carries price provenance
    (see PricedClose) for evidence building.
    """
    return resolve_latest_close(price_bars, period_end)


def latest_close_on_or_before_sorted_diagnosed(
    sorted_bars: tuple[PriceBar, ...], period_end: date
) -> tuple[Decimal | None, str | None]:
    """Latest usable close plus its not-available reason, binary-searched.

    `sorted_bars` must already be sorted ascending by trade_date (one
    sort per engine run). The diagnosis still distinguishes nothing
    stored / only later bars / latest bar too old from bars in the
    freshness window that failed validation or disagree, using only
    the window slice plus the boundary bars.
    """
    index = bisect_right(sorted_bars, period_end, key=lambda bar: bar.trade_date)
    if index == 0:
        if not sorted_bars:
            return None, "no stored price bar for this company"
        return None, (
            f"no stored price bar on or before the period end "
            f"{period_end.isoformat()}; the earliest stored bar is "
            f"{sorted_bars[0].trade_date.isoformat()}"
        )
    config_max_age, _precedence = _price_policy_values()
    # Bars older than the freshness window can never win; slice them off
    # with a second binary search instead of scanning the whole history.
    window_start = period_end - timedelta(days=config_max_age)
    start = bisect_right(
        sorted_bars, window_start - timedelta(days=1), key=lambda bar: bar.trade_date
    )
    if start >= index:
        latest = sorted_bars[index - 1].trade_date
        return None, (
            f"the latest stored price bar ({latest.isoformat()}) is more "
            f"than {config_max_age} days before the period end "
            f"{period_end.isoformat()}, so it is too old to use"
        )
    return resolve_latest_close_diagnosed(sorted_bars[start:index], period_end)


def latest_close_on_or_before_sorted(
    sorted_bars: tuple[PriceBar, ...], period_end: date
) -> Decimal | None:
    """Latest stored close on or before `period_end`, binary-searched.

    Same lookup as latest_close_on_or_before_sorted_diagnosed, without
    the not-available reason.
    """
    priced, _reason = latest_close_on_or_before_sorted_diagnosed(sorted_bars, period_end)
    return priced


def resolve_dividends_per_share(items: Mapping[str, Decimal], metric_id: str) -> Decimal:
    """Dividend per share: the item itself, else dividends paid / shares outstanding."""
    direct = items.get("dividends_per_share")
    if direct is not None:
        return require_non_negative(direct, metric_id=metric_id, item_name="dividends_per_share")
    dividends_paid = items.get("dividends_paid")
    shares = items.get("shares_outstanding")
    if dividends_paid is None or shares is None:
        raise MetricUnavailable(
            "insufficient_data",
            f"missing input 'dividends_per_share' (or dividends_paid / "
            f"shares_outstanding) for {metric_id}",
        )
    require_non_negative(dividends_paid, metric_id=metric_id, item_name="dividends_paid")
    return divide_positive(
        dividends_paid, shares, metric_id=metric_id, denominator_name="shares outstanding"
    )


def working_capital(items: Mapping[str, Decimal], metric_id: str) -> Decimal:
    """Working capital: current assets minus current liabilities."""
    current_assets = require_input(items, "current_assets", metric_id)
    current_liabilities = require_input(items, "current_liabilities", metric_id)
    return current_assets - current_liabilities
