# m3_analysis — named-model formulas (MET-024 to MET-026; Piotroski, Altman, Sloan).
"""Named-model fidelity (RM-06, AUD-040).

Piotroski (2000) F-Score is an annual model; signal 5 is the original
leverage test — long-term debt divided by average total assets falling
year on year (equal leverage scores 0) — not the earlier raw-debt
simplification. Signal 7 is no new share issuance: shares outstanding
not rising, split-adjusted when a ``split_factor`` item is reported
(prior shares x factor); without split data a split is indistinguishable
from issuance and that limitation is documented, never guessed away.
Altman (1968) Z-Score is the original manufacturing-company model with
published weights; it does not apply to Financials (config exclusion)
and cannot be proven applicable for an Unknown sector. Total liabilities
are assets minus equity (the reported equity line may include
noncontrolling interest depending on the tag; the tag is disclosed in
Evidence). Both models are annual-only: quarterly inputs are
insufficient_data rather than unannualised quarter scores. Sloan (1996)
accrual ratio uses same-duration net income and operating cash flow.
"""

from decimal import Decimal

from app.modules.m3_analysis.domain.efficiency import calculate_asset_turnover
from app.modules.m3_analysis.domain.errors import MetricUnavailable
from app.modules.m3_analysis.domain.inputs import (
    FormulaInputs,
    average_value,
    divide_positive,
    require_input,
    require_non_negative,
    require_prior_input,
    require_share_price,
    working_capital,
)
from app.modules.m3_analysis.domain.liquidity import calculate_current_ratio
from app.modules.m3_analysis.domain.profitability import (
    calculate_gross_margin,
    calculate_return_on_assets,
)


def _require_annual(inputs: FormulaInputs, model: str) -> None:
    if inputs.period_type != "annual":
        raise MetricUnavailable(
            "insufficient_data",
            f"{model} is an annual model; a {inputs.period_type} period "
            f"does not produce a comparable score for {inputs.metric_id}",
        )


def _prior_inputs(inputs: FormulaInputs) -> FormulaInputs:
    """Shift one period back so a formula can be evaluated on the prior period."""
    if inputs.prior is None or inputs.prior2 is None:
        reason = inputs.prior_gap_reason or inputs.prior2_gap_reason
        raise MetricUnavailable(
            "insufficient_data",
            reason or f"Piotroski F-Score needs three consecutive periods for {inputs.metric_id}",
        )
    return FormulaInputs(
        metric_id=inputs.metric_id,
        current=inputs.prior,
        prior=inputs.prior2,
        prior2=None,
        share_price=None,
        sector=inputs.sector,
        period_type=inputs.period_type,
    )


def calculate_piotroski_f_score(inputs: FormulaInputs) -> Decimal:
    """Piotroski F-Score: sum of 9 yes/no signals, each 1 point if true, 0 if false."""
    _require_annual(inputs, "Piotroski F-Score")
    metric_id = inputs.metric_id
    net_income = require_input(inputs.current, "net_income", metric_id)
    operating_cash_flow = require_input(inputs.current, "operating_cash_flow", metric_id)
    long_term_debt = require_non_negative(
        require_input(inputs.current, "long_term_debt", metric_id),
        metric_id=metric_id,
        item_name="long_term_debt",
    )
    long_term_debt_last = require_non_negative(
        require_prior_input(
            inputs.prior, "long_term_debt", metric_id, gap_reason=inputs.prior_gap_reason
        ),
        metric_id=metric_id,
        item_name="long_term_debt",
    )
    shares = require_input(inputs.current, "shares_outstanding", metric_id)
    shares_last = require_prior_input(
        inputs.prior, "shares_outstanding", metric_id, gap_reason=inputs.prior_gap_reason
    )
    if shares <= Decimal("0") or shares_last <= Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data",
            f"shares outstanding is not positive for {metric_id}, so the "
            "share-issuance signal cannot be judged",
        )
    # Split adjustment: when the filing data carries a split factor for
    # the period, prior shares are restated by it before the issuance
    # test, so a 2-for-1 split is not read as new issuance.
    split_factor = inputs.current.get("split_factor")
    if split_factor is not None:
        if split_factor <= Decimal("0"):
            raise MetricUnavailable(
                "insufficient_data",
                f"split_factor is not positive ({split_factor}) for {metric_id}",
            )
        shares_last = shares_last * split_factor

    total_assets = require_input(inputs.current, "total_assets", metric_id)
    total_assets_last = require_prior_input(
        inputs.prior, "total_assets", metric_id, gap_reason=inputs.prior_gap_reason
    )
    prior_inputs = _prior_inputs(inputs)
    total_assets_last2 = require_prior_input(
        inputs.prior2, "total_assets", metric_id, gap_reason=inputs.prior2_gap_reason
    )
    # Signal 5 (original): leverage = long-term debt / average total
    # assets, lower than last year. Equal leverage scores 0.
    leverage = divide_positive(
        long_term_debt,
        average_value(total_assets, total_assets_last),
        metric_id=metric_id,
        denominator_name="average total assets",
    )
    leverage_last = divide_positive(
        long_term_debt_last,
        average_value(total_assets_last, total_assets_last2),
        metric_id=metric_id,
        denominator_name="average total assets",
    )

    return_on_assets = calculate_return_on_assets(inputs)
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
        leverage < leverage_last,
        current_ratio > current_ratio_last,
        shares <= shares_last,
        gross_margin > gross_margin_last,
        asset_turnover > asset_turnover_last,
    )
    return Decimal(sum(1 for signal in signals if signal))


def calculate_altman_z_score(inputs: FormulaInputs) -> Decimal:
    """Altman Z-Score: 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 1.0*X5 (Altman, 1968)."""
    _require_annual(inputs, "Altman Z-Score")
    metric_id = inputs.metric_id
    if inputs.sector == "Financials":
        raise MetricUnavailable(
            "not_applicable",
            f"Altman Z-Score does not apply to the Financials sector for {metric_id}",
        )
    if inputs.sector.strip().lower() in ("", "unknown", "unclassified"):
        raise MetricUnavailable(
            "insufficient_data",
            f"sector is unknown for {metric_id}, so Altman Z-Score "
            "applicability (not a financial company) cannot be proven",
        )
    total_assets = require_input(inputs.current, "total_assets", metric_id)
    equity = require_input(inputs.current, "shareholders_equity", metric_id)
    total_liabilities = total_assets - equity
    retained_earnings = require_input(inputs.current, "retained_earnings", metric_id)
    operating_income = require_input(inputs.current, "operating_income", metric_id)
    revenue = require_non_negative(
        require_input(inputs.current, "revenue", metric_id),
        metric_id=metric_id,
        item_name="revenue",
    )
    share_price = require_share_price(inputs)
    shares = require_input(inputs.current, "shares_outstanding", metric_id)
    if shares <= Decimal("0"):
        raise MetricUnavailable(
            "insufficient_data",
            f"shares outstanding is not positive ({shares}) for {metric_id}",
        )
    market_value_of_equity = share_price * shares

    x1 = divide_positive(
        working_capital(inputs.current, metric_id),
        total_assets,
        metric_id=metric_id,
        denominator_name="total assets",
    )
    x2 = divide_positive(
        retained_earnings, total_assets, metric_id=metric_id, denominator_name="total assets"
    )
    x3 = divide_positive(
        operating_income, total_assets, metric_id=metric_id, denominator_name="total assets"
    )
    x4 = divide_positive(
        market_value_of_equity,
        total_liabilities,
        metric_id=metric_id,
        denominator_name="total liabilities",
    )
    x5 = divide_positive(
        revenue, total_assets, metric_id=metric_id, denominator_name="total assets"
    )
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
    total_assets_last = require_prior_input(
        inputs.prior, "total_assets", metric_id, gap_reason=inputs.prior_gap_reason
    )
    return divide_positive(
        net_income - operating_cash_flow,
        average_value(total_assets, total_assets_last),
        metric_id=metric_id,
        denominator_name="average total assets",
    )
