#!/usr/bin/env python3
"""Independent golden calculator for Step 5 (M3) metrics.

Hand-calculates all 26 catalogue formulas from docs/04-specs/formulas.md
in pure Decimal arithmetic. Never imports engine code. Mirrors the engine's
documented edge semantics:

- missing input -> insufficient_data (never a guess);
- zero or negative denominator -> insufficient_data (RM-06 convention:
  sign-flipping bases are not meaningful ratios);
- effective tax rate outside [0, 1] -> insufficient_data, never clamped;
- Piotroski signal 5 is original leverage (long-term debt / average
  total assets falling), signal 7 no share issuance;
- no inventory in either period -> not_applicable for quick ratio,
  inventory turnover and receivables turnover;
- Financials sector -> not_applicable for Altman Z-Score (MET-025);
- Piotroski F-Score needs three periods;
- trends attach only when both periods computed.

Usage (from the repo root):
  python3 backend/tests/golden/m3_golden_calc.py <fixture.json>  # fill expected, print table
  python3 backend/tests/golden/m3_golden_calc.py --check <fixture.json>  # verify stored expected
"""

import json
import sys
from collections.abc import Callable
from decimal import Decimal
from typing import Any

Items = dict[str, Decimal]
"""One period's statement items (name -> Decimal value)."""

MetricFn = Callable[[Items, Items | None, Items | None, Decimal | None, str], Decimal]
"""One golden formula: (current, prior, prior2, share price, sector) -> value."""

ZERO = Decimal("0")
ONE = Decimal("1")
TWO = Decimal("2")

# The only sector exclusion in the catalogue (config/metrics.yaml).
EXCLUDE_SECTORS = {"MET-025": ("Financials",)}


class Unavailable(Exception):
    """A metric that cannot be computed, with its status and reason."""

    def __init__(self, status: str, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason


def req(items: Items, key: str, metric_id: str) -> Decimal:
    value = items.get(key)
    if value is None:
        raise Unavailable("insufficient_data", f"missing input '{key}' for {metric_id}")
    return value


def req_prior(prior: Items | None, key: str, metric_id: str) -> Decimal:
    if prior is None:
        raise Unavailable("insufficient_data", f"missing prior-period statement for {metric_id}")
    return req(prior, key, metric_id)


def avg(current: Decimal, prior_value: Decimal) -> Decimal:
    return (current + prior_value) / TWO


def div(numerator: Decimal, denominator: Decimal, metric_id: str, denominator_name: str) -> Decimal:
    if denominator <= ZERO:
        raise Unavailable(
            "insufficient_data",
            f"denominator '{denominator_name}' is not positive ({denominator}) "
            f"for {metric_id}, so the ratio is not meaningful",
        )
    return numerator / denominator


def resolve_debt(items: Items, metric_id: str) -> Decimal:
    direct = items.get("interest_bearing_debt")
    if direct is not None:
        return direct
    long_term = items.get("long_term_debt")
    short_term = items.get("short_term_debt")
    if long_term is not None and short_term is not None:
        return long_term + short_term
    raise Unavailable(
        "insufficient_data",
        f"missing input 'interest_bearing_debt' (or long_term_debt + short_term_debt) "
        f"for {metric_id}",
    )


def resolve_tax_rate(items: Items, metric_id: str) -> Decimal:
    direct = items.get("tax_rate")
    if direct is not None:
        rate = direct
    else:
        tax_expense = items.get("income_tax_expense")
        pre_tax_income = items.get("pre_tax_income")
        if tax_expense is None or pre_tax_income is None:
            raise Unavailable(
                "insufficient_data",
                f"missing input 'tax_rate' (or income_tax_expense / pre_tax_income) "
                f"for {metric_id}",
            )
        if pre_tax_income <= ZERO:
            raise Unavailable(
                "insufficient_data",
                f"denominator 'pre_tax_income' is not positive ({pre_tax_income}) "
                f"for {metric_id}, so an effective tax rate is not meaningful",
            )
        rate = tax_expense / pre_tax_income
    if rate < ZERO or rate > ONE:
        raise Unavailable(
            "insufficient_data",
            f"effective tax rate {rate} is outside [0, 1] for {metric_id}; "
            "NOPAT is not meaningful and the rate is never clamped",
        )
    return rate


def resolve_dps(items: Items, metric_id: str) -> Decimal:
    direct = items.get("dividends_per_share")
    if direct is not None:
        return direct
    dividends_paid = items.get("dividends_paid")
    shares = items.get("shares_outstanding")
    if dividends_paid is None or shares is None:
        raise Unavailable(
            "insufficient_data",
            f"missing input 'dividends_per_share' (or dividends_paid / "
            f"shares_outstanding) for {metric_id}",
        )
    if shares == ZERO:
        raise Unavailable(
            "insufficient_data", f"denominator 'shares_outstanding' is zero for {metric_id}"
        )
    return dividends_paid / shares


def working_capital(items: Items, metric_id: str) -> Decimal:
    current_assets = req(items, "current_assets", metric_id)
    current_liabilities = req(items, "current_liabilities", metric_id)
    return current_assets - current_liabilities


def require_price(price: Decimal | None, metric_id: str) -> Decimal:
    if price is None:
        raise Unavailable(
            "insufficient_data",
            f"missing input 'share_price' (no stored price bar) for {metric_id}",
        )
    return price


# --- Growth (MET-001, MET-002) ---


def calc_met_001(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    revenue = req(cur, "revenue", "MET-001")
    revenue_last = req_prior(prior, "revenue", "MET-001")
    return div(revenue - revenue_last, revenue_last, "MET-001", "revenue last period")


def calc_met_002(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    net_income = req(cur, "net_income", "MET-002")
    net_income_last = req_prior(prior, "net_income", "MET-002")
    return div(
        net_income - net_income_last,
        net_income_last,
        "MET-002",
        "net income last period",
    )


# --- Profitability (MET-003 to MET-008) ---


def calc_met_003(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    gross_profit = req(cur, "gross_profit", "MET-003")
    revenue = req(cur, "revenue", "MET-003")
    return div(gross_profit, revenue, "MET-003", "revenue")


def calc_met_004(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    operating_income = req(cur, "operating_income", "MET-004")
    revenue = req(cur, "revenue", "MET-004")
    return div(operating_income, revenue, "MET-004", "revenue")


def calc_met_005(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    net_income = req(cur, "net_income", "MET-005")
    revenue = req(cur, "revenue", "MET-005")
    return div(net_income, revenue, "MET-005", "revenue")


def calc_met_006(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    net_income = req(cur, "net_income", "MET-006")
    equity = req(cur, "shareholders_equity", "MET-006")
    equity_last = req_prior(prior, "shareholders_equity", "MET-006")
    return div(net_income, avg(equity, equity_last), "MET-006", "average shareholders' equity")


def calc_met_007(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    net_income = req(cur, "net_income", "MET-007")
    total_assets = req(cur, "total_assets", "MET-007")
    total_assets_last = req_prior(prior, "total_assets", "MET-007")
    return div(net_income, avg(total_assets, total_assets_last), "MET-007", "average total assets")


def calc_roa(cur: Items, prior: Items | None, metric_id: str) -> Decimal:
    net_income = req(cur, "net_income", metric_id)
    total_assets = req(cur, "total_assets", metric_id)
    total_assets_last = req_prior(prior, "total_assets", metric_id)
    return div(net_income, avg(total_assets, total_assets_last), metric_id, "average total assets")


def calc_met_008(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    operating_income = req(cur, "operating_income", "MET-008")
    tax_rate = resolve_tax_rate(cur, "MET-008")
    nopat = operating_income * (ONE - tax_rate)
    equity = req(cur, "shareholders_equity", "MET-008")
    debt = resolve_debt(cur, "MET-008")
    return div(nopat, equity + debt, "MET-008", "invested capital")


# --- Liquidity (MET-009, MET-010) ---


def calc_met_009(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    current_assets = req(cur, "current_assets", "MET-009")
    current_liabilities = req(cur, "current_liabilities", "MET-009")
    return div(current_assets, current_liabilities, "MET-009", "current liabilities")


def calc_met_010(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    current_assets = req(cur, "current_assets", "MET-010")
    current_liabilities = req(cur, "current_liabilities", "MET-010")
    inventory = cur.get("inventory")
    if inventory is None:
        prior_inventory = prior.get("inventory") if prior is not None else None
        if prior_inventory is None:
            raise Unavailable(
                "not_applicable",
                "quick ratio does not apply: no inventory reported for MET-010",
            )
        raise Unavailable("insufficient_data", "missing input 'inventory' for MET-010")
    return div(current_assets - inventory, current_liabilities, "MET-010", "current liabilities")


# --- Leverage (MET-011 to MET-013) ---


def calc_met_011(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    debt = resolve_debt(cur, "MET-011")
    equity = req(cur, "shareholders_equity", "MET-011")
    return div(debt, equity, "MET-011", "shareholders' equity")


def calc_met_012(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    debt = resolve_debt(cur, "MET-012")
    total_assets = req(cur, "total_assets", "MET-012")
    return div(debt, total_assets, "MET-012", "total assets")


def calc_met_013(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    operating_income = req(cur, "operating_income", "MET-013")
    interest_expense = req(cur, "interest_expense", "MET-013")
    return div(operating_income, interest_expense, "MET-013", "interest expense")


# --- Cash flow (MET-014 to MET-016) ---


def calc_met_014(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    return req(cur, "operating_cash_flow", "MET-014")


def calc_fcf(cur: Items, metric_id: str) -> Decimal:
    operating_cash_flow = req(cur, "operating_cash_flow", metric_id)
    capital_expenditure = req(cur, "capital_expenditure", metric_id)
    return operating_cash_flow - capital_expenditure


def calc_met_015(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    return calc_fcf(cur, "MET-015")


def calc_met_016(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    free_cash_flow = calc_fcf(cur, "MET-016")
    revenue = req(cur, "revenue", "MET-016")
    return div(free_cash_flow, revenue, "MET-016", "revenue")


# --- Efficiency (MET-017 to MET-019) ---


def calc_met_017(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    revenue = req(cur, "revenue", "MET-017")
    total_assets = req(cur, "total_assets", "MET-017")
    total_assets_last = req_prior(prior, "total_assets", "MET-017")
    return div(revenue, avg(total_assets, total_assets_last), "MET-017", "average total assets")


def avg_reported_item(
    cur: Items, prior: Items | None, key: str, label: str, metric_id: str
) -> Decimal:
    current_value = cur.get(key)
    prior_value = prior.get(key) if prior is not None else None
    if current_value is None and prior_value is None:
        raise Unavailable(
            "not_applicable", f"{label} does not apply: no {key} reported for {metric_id}"
        )
    if current_value is None or prior_value is None:
        raise Unavailable("insufficient_data", f"missing input '{key}' for {metric_id}")
    return avg(current_value, prior_value)


def calc_met_018(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    cost_of_goods_sold = req(cur, "cost_of_goods_sold", "MET-018")
    average_inventory = avg_reported_item(cur, prior, "inventory", "inventory turnover", "MET-018")
    return div(cost_of_goods_sold, average_inventory, "MET-018", "average inventory")


def calc_met_019(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    revenue = req(cur, "revenue", "MET-019")
    average_receivables = avg_reported_item(
        cur, prior, "trade_receivables", "receivables turnover", "MET-019"
    )
    return div(revenue, average_receivables, "MET-019", "average trade receivables")


# --- Valuation (MET-020 to MET-023) ---


def calc_met_020(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    share_price = require_price(price, "MET-020")
    net_income = req(cur, "net_income", "MET-020")
    shares = req(cur, "shares_outstanding", "MET-020")
    eps = div(net_income, shares, "MET-020", "shares outstanding")
    return div(share_price, eps, "MET-020", "earnings per share")


def calc_met_021(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    share_price = require_price(price, "MET-021")
    equity = req(cur, "shareholders_equity", "MET-021")
    shares = req(cur, "shares_outstanding", "MET-021")
    bvps = div(equity, shares, "MET-021", "shares outstanding")
    return div(share_price, bvps, "MET-021", "book value per share")


def calc_met_022(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    share_price = require_price(price, "MET-022")
    shares = req(cur, "shares_outstanding", "MET-022")
    debt = resolve_debt(cur, "MET-022")
    cash = req(cur, "cash_and_equivalents", "MET-022")
    enterprise_value = share_price * shares + debt - cash
    operating_income = req(cur, "operating_income", "MET-022")
    depreciation = req(cur, "depreciation_and_amortisation", "MET-022")
    ebitda = operating_income + depreciation
    return div(enterprise_value, ebitda, "MET-022", "EBITDA")


def calc_met_023(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    share_price = require_price(price, "MET-023")
    dividends_per_share = resolve_dps(cur, "MET-023")
    return div(dividends_per_share, share_price, "MET-023", "share price")


# --- Named models (MET-024 to MET-026) ---


def calc_current_ratio(cur: Items, metric_id: str) -> Decimal:
    current_assets = req(cur, "current_assets", metric_id)
    current_liabilities = req(cur, "current_liabilities", metric_id)
    return div(current_assets, current_liabilities, metric_id, "current liabilities")


def calc_gross_margin(cur: Items, metric_id: str) -> Decimal:
    gross_profit = req(cur, "gross_profit", metric_id)
    revenue = req(cur, "revenue", metric_id)
    return div(gross_profit, revenue, metric_id, "revenue")


def calc_asset_turnover(cur: Items, prior: Items | None, metric_id: str) -> Decimal:
    revenue = req(cur, "revenue", metric_id)
    total_assets = req(cur, "total_assets", metric_id)
    total_assets_last = req_prior(prior, "total_assets", metric_id)
    return div(revenue, avg(total_assets, total_assets_last), metric_id, "average total assets")


def calc_met_024(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    metric_id = "MET-024"
    net_income = req(cur, "net_income", metric_id)
    operating_cash_flow = req(cur, "operating_cash_flow", metric_id)
    long_term_debt = req(cur, "long_term_debt", metric_id)
    long_term_debt_last = req_prior(prior, "long_term_debt", metric_id)
    shares = req(cur, "shares_outstanding", metric_id)
    shares_last = req_prior(prior, "shares_outstanding", metric_id)

    roa = calc_roa(cur, prior, metric_id)
    if prior is None or prior2 is None:
        raise Unavailable(
            "insufficient_data", f"Piotroski F-Score needs three periods for {metric_id}"
        )
    roa_last = calc_roa(prior, prior2, metric_id)
    current_ratio = calc_current_ratio(cur, metric_id)
    current_ratio_last = calc_current_ratio(prior, metric_id)
    gross_margin = calc_gross_margin(cur, metric_id)
    gross_margin_last = calc_gross_margin(prior, metric_id)
    asset_turnover = calc_asset_turnover(cur, prior, metric_id)
    asset_turnover_last = calc_asset_turnover(prior, prior2, metric_id)

    total_assets = req(cur, "total_assets", metric_id)
    total_assets_last = req_prior(prior, "total_assets", metric_id)
    total_assets_last2 = req_prior(prior2, "total_assets", metric_id)
    leverage = div(
        long_term_debt, avg(total_assets, total_assets_last), metric_id, "average total assets"
    )
    leverage_last = div(
        long_term_debt_last,
        avg(total_assets_last, total_assets_last2),
        metric_id,
        "average total assets",
    )
    signals = (
        roa > ZERO,
        operating_cash_flow > ZERO,
        roa > roa_last,
        operating_cash_flow > net_income,
        leverage < leverage_last,
        current_ratio > current_ratio_last,
        shares <= shares_last,
        gross_margin > gross_margin_last,
        asset_turnover > asset_turnover_last,
    )
    return Decimal(sum(1 for signal in signals if signal))


def calc_met_025(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    metric_id = "MET-025"
    total_assets = req(cur, "total_assets", metric_id)
    equity = req(cur, "shareholders_equity", metric_id)
    total_liabilities = total_assets - equity
    retained_earnings = req(cur, "retained_earnings", metric_id)
    operating_income = req(cur, "operating_income", metric_id)
    revenue = req(cur, "revenue", metric_id)
    share_price = require_price(price, metric_id)
    shares = req(cur, "shares_outstanding", metric_id)
    market_value_of_equity = share_price * shares

    x1 = div(working_capital(cur, metric_id), total_assets, metric_id, "total assets")
    x2 = div(retained_earnings, total_assets, metric_id, "total assets")
    x3 = div(operating_income, total_assets, metric_id, "total assets")
    x4 = div(market_value_of_equity, total_liabilities, metric_id, "total liabilities")
    x5 = div(revenue, total_assets, metric_id, "total assets")
    return (
        Decimal("1.2") * x1
        + Decimal("1.4") * x2
        + Decimal("3.3") * x3
        + Decimal("0.6") * x4
        + Decimal("1.0") * x5
    )


def calc_met_026(
    cur: Items, prior: Items | None, prior2: Items | None, price: Decimal | None, sector: str
) -> Decimal:
    metric_id = "MET-026"
    net_income = req(cur, "net_income", metric_id)
    operating_cash_flow = req(cur, "operating_cash_flow", metric_id)
    total_assets = req(cur, "total_assets", metric_id)
    total_assets_last = req_prior(prior, "total_assets", metric_id)
    return div(
        net_income - operating_cash_flow,
        avg(total_assets, total_assets_last),
        metric_id,
        "average total assets",
    )


FORMULAS: dict[str, MetricFn] = {
    "MET-001": calc_met_001,
    "MET-002": calc_met_002,
    "MET-003": calc_met_003,
    "MET-004": calc_met_004,
    "MET-005": calc_met_005,
    "MET-006": calc_met_006,
    "MET-007": calc_met_007,
    "MET-008": calc_met_008,
    "MET-009": calc_met_009,
    "MET-010": calc_met_010,
    "MET-011": calc_met_011,
    "MET-012": calc_met_012,
    "MET-013": calc_met_013,
    "MET-014": calc_met_014,
    "MET-015": calc_met_015,
    "MET-016": calc_met_016,
    "MET-017": calc_met_017,
    "MET-018": calc_met_018,
    "MET-019": calc_met_019,
    "MET-020": calc_met_020,
    "MET-021": calc_met_021,
    "MET-022": calc_met_022,
    "MET-023": calc_met_023,
    "MET-024": calc_met_024,
    "MET-025": calc_met_025,
    "MET-026": calc_met_026,
}

METRIC_IDS = [f"MET-{n:03d}" for n in range(1, 27)]
METRIC_NAMES = {
    "MET-001": "Revenue growth",
    "MET-002": "Net income growth",
    "MET-003": "Gross margin",
    "MET-004": "Operating margin",
    "MET-005": "Net margin",
    "MET-006": "Return on equity",
    "MET-007": "Return on assets",
    "MET-008": "Return on invested capital",
    "MET-009": "Current ratio",
    "MET-010": "Quick ratio",
    "MET-011": "Debt-to-equity",
    "MET-012": "Debt-to-assets",
    "MET-013": "Interest coverage",
    "MET-014": "Operating cash flow",
    "MET-015": "Free cash flow",
    "MET-016": "Free cash flow margin",
    "MET-017": "Asset turnover",
    "MET-018": "Inventory turnover",
    "MET-019": "Receivables turnover",
    "MET-020": "Price-to-earnings",
    "MET-021": "Price-to-book",
    "MET-022": "EV/EBITDA",
    "MET-023": "Dividend yield",
    "MET-024": "Piotroski F-Score",
    "MET-025": "Altman Z-Score",
    "MET-026": "Sloan accrual ratio",
}


def compute_expected(
    fixture: dict[str, Any],
) -> dict[str, dict[str, dict[str, Any]]]:
    """Compute the expected section for one fixture (status, value, reason, trend)."""
    sector = fixture["company"]["sector"]
    periods = sorted(fixture["periods"], key=lambda p: p["period_end"])
    prices = sorted(fixture["prices"], key=lambda p: p["trade_date"])
    parsed_periods = [
        (p["period_end"], {k: Decimal(v) for k, v in p["items"].items()}) for p in periods
    ]

    expected: dict[str, dict[str, dict[str, Any]]] = {}
    previous: dict[str, dict[str, Any]] = {}
    for index, (period_end, items) in enumerate(parsed_periods):
        prior = parsed_periods[index - 1][1] if index >= 1 else None
        prior2 = parsed_periods[index - 2][1] if index >= 2 else None
        share_price = None
        for price_entry in prices:
            if price_entry["trade_date"] <= period_end:
                share_price = Decimal(price_entry["close"])
        period_expected: dict[str, dict[str, Any]] = {}
        for metric_id in METRIC_IDS:
            entry: dict[str, Any]
            if sector in EXCLUDE_SECTORS.get(metric_id, ()):
                entry = {
                    "status": "not_applicable",
                    "value": None,
                    "reason": (f"{METRIC_NAMES[metric_id]} does not apply to the {sector} sector."),
                    "trend": None,
                }
            else:
                try:
                    value = FORMULAS[metric_id](items, prior, prior2, share_price, sector)
                except Unavailable as exc:
                    entry = {
                        "status": exc.status,
                        "value": None,
                        "reason": exc.reason,
                        "trend": None,
                    }
                else:
                    entry = {"status": "computed", "value": str(value), "reason": "", "trend": None}
            prev_entry = previous.get(metric_id)
            if (
                entry["status"] == "computed"
                and prev_entry is not None
                and prev_entry["status"] == "computed"
            ):
                prev_value = Decimal(prev_entry["value"])
                value_now = Decimal(entry["value"])
                change = value_now - prev_value
                direction = "up" if change > 0 else "down" if change < 0 else "flat"
                entry["trend"] = {
                    "previous_value": str(prev_value),
                    "change": str(change),
                    "direction": direction,
                }
            period_expected[metric_id] = entry
            previous[metric_id] = entry
        expected[period_end] = period_expected
    return expected


def print_table(fixture: dict[str, Any], expected: dict[str, dict[str, dict[str, Any]]]) -> None:
    """Print a readable table of the computed expected values."""
    name = fixture["company"]["name"]
    print(f"{name} — expected values (independent calculator)")
    for period_end in sorted(expected):
        print(f"\nPeriod {period_end}")
        for metric_id in METRIC_IDS:
            entry = expected[period_end][metric_id]
            if entry["status"] == "computed":
                trend = ""
                if entry["trend"] is not None:
                    trend = (
                        f"  trend {entry['trend']['direction']} "
                        f"(prev {entry['trend']['previous_value']}, "
                        f"change {entry['trend']['change']})"
                    )
                print(f"  {metric_id}: {entry['value']}{trend}")
            else:
                print(f"  {metric_id}: {entry['status']} — {entry['reason']}")


def main(argv: list[str]) -> int:
    check = "--check" in argv
    args = [a for a in argv if a != "--check"]
    if len(args) != 1:
        print("usage: m3_golden_calc.py [--check] <fixture.json>", file=sys.stderr)
        return 2
    path = args[0]
    with open(path, encoding="utf-8") as handle:
        fixture = json.load(handle)
    expected = compute_expected(fixture)
    if check:
        stored = fixture.get("expected", {})
        problems = []
        for period_end, period_expected in expected.items():
            stored_period = stored.get(period_end)
            if stored_period is None:
                problems.append(f"{period_end}: no stored expected section")
                continue
            for metric_id in METRIC_IDS:
                want = period_expected[metric_id]
                got = stored_period.get(metric_id)
                if got is None:
                    problems.append(f"{period_end} {metric_id}: missing stored entry")
                    continue
                if got["status"] != want["status"]:
                    problems.append(
                        f"{period_end} {metric_id}: status stored {got['status']}"
                        f" != computed {want['status']}"
                    )
                elif want["status"] == "computed" and got["value"] != want["value"]:
                    problems.append(
                        f"{period_end} {metric_id}: value stored {got['value']}"
                        f" != computed {want['value']}"
                    )
                elif want["trend"] is None and got.get("trend") is not None:
                    problems.append(f"{period_end} {metric_id}: stored trend but none computed")
                elif want["trend"] is not None:
                    got_trend = got.get("trend") or {}
                    for field in ("previous_value", "change", "direction"):
                        if got_trend.get(field) != want["trend"][field]:
                            problems.append(
                                f"{period_end} {metric_id}: trend {field} stored "
                                f"{got_trend.get(field)} != computed {want['trend'][field]}"
                            )
        if problems:
            print(f"CHECK FAILED ({len(problems)} mismatches) for {path}:")
            for problem in problems:
                print(f"  - {problem}")
            return 1
        print(f"CHECK OK: stored expected matches the independent calculation ({path})")
        return 0
    fixture["expected"] = expected
    fixture["expected_computed_by"] = (
        "Independent calculator backend/tests/golden/m3_golden_calc.py from "
        "docs/04-specs/formulas.md (Decimal arithmetic, no engine code), run 2026-12-09."
    )
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(fixture, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print_table(fixture, expected)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
