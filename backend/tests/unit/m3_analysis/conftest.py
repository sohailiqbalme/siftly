# m3_analysis — shared catalogue worked-example inputs ("TEST", illustrative numbers).

from decimal import Decimal

import pytest

from app.modules.m3_analysis.domain.inputs import FormulaInputs

pytestmark = pytest.mark.unit

# The catalogue worked example (docs/04-specs/formulas.md): one made-up company,
# labelled "Example — illustrative numbers, not a real company". Money in $ million.
EXAMPLE_CURRENT: dict[str, Decimal] = {
    "revenue": Decimal("1000"),
    "cost_of_goods_sold": Decimal("600"),
    "gross_profit": Decimal("400"),
    "operating_income": Decimal("200"),
    "interest_expense": Decimal("20"),
    "income_tax_expense": Decimal("40"),
    "pre_tax_income": Decimal("160"),
    "tax_rate": Decimal("0.25"),
    "net_income": Decimal("120"),
    "total_assets": Decimal("1500"),
    "current_assets": Decimal("500"),
    "current_liabilities": Decimal("250"),
    "inventory": Decimal("150"),
    "cash_and_equivalents": Decimal("100"),
    "trade_receivables": Decimal("120"),
    "shareholders_equity": Decimal("600"),
    "retained_earnings": Decimal("300"),
    "long_term_debt": Decimal("400"),
    "short_term_debt": Decimal("0"),
    "interest_bearing_debt": Decimal("400"),
    "operating_cash_flow": Decimal("180"),
    "capital_expenditure": Decimal("60"),
    "depreciation_and_amortisation": Decimal("50"),
    "dividends_per_share": Decimal("3.00"),
    "shares_outstanding": Decimal("10.0"),
}

EXAMPLE_PRIOR: dict[str, Decimal] = {
    "revenue": Decimal("900"),
    "cost_of_goods_sold": Decimal("550"),
    "gross_profit": Decimal("350"),
    "operating_income": Decimal("180"),
    "interest_expense": Decimal("18"),
    "tax_rate": Decimal("0.25"),
    "net_income": Decimal("100"),
    "total_assets": Decimal("1400"),
    "current_assets": Decimal("450"),
    "current_liabilities": Decimal("250"),
    "inventory": Decimal("130"),
    "cash_and_equivalents": Decimal("90"),
    "trade_receivables": Decimal("100"),
    "shareholders_equity": Decimal("540"),
    "retained_earnings": Decimal("250"),
    "long_term_debt": Decimal("380"),
    "short_term_debt": Decimal("0"),
    "interest_bearing_debt": Decimal("380"),
    "operating_cash_flow": Decimal("160"),
    "capital_expenditure": Decimal("50"),
    "depreciation_and_amortisation": Decimal("45"),
    "dividends_per_share": Decimal("2.50"),
    "shares_outstanding": Decimal("9.5"),
}

EXAMPLE_PRIOR2: dict[str, Decimal] = {
    "revenue": Decimal("850"),
    "gross_profit": Decimal("320"),
    "net_income": Decimal("90"),
    "total_assets": Decimal("1300"),
    "current_assets": Decimal("420"),
    "current_liabilities": Decimal("240"),
    "inventory": Decimal("120"),
    "shareholders_equity": Decimal("500"),
    "long_term_debt": Decimal("360"),
    "operating_cash_flow": Decimal("150"),
    "shares_outstanding": Decimal("9.0"),
}

EXAMPLE_SHARE_PRICE = Decimal("120")


def make_inputs(
    metric_id: str,
    *,
    current: dict[str, Decimal] | None = None,
    prior: dict[str, Decimal] | None = None,
    prior2: dict[str, Decimal] | None = None,
    share_price: Decimal | None = EXAMPLE_SHARE_PRICE,
    sector: str = "Technology",
) -> FormulaInputs:
    """Build FormulaInputs from the catalogue example, with overrides."""
    return FormulaInputs(
        metric_id=metric_id,
        current=dict(EXAMPLE_CURRENT if current is None else current),
        prior=dict(EXAMPLE_PRIOR if prior is None else prior),
        prior2=dict(EXAMPLE_PRIOR2 if prior2 is None else prior2),
        share_price=share_price,
        sector=sector,
    )


def assert_close(actual: Decimal, expected: Decimal, tolerance: Decimal) -> None:
    """Assert two Decimals agree within an absolute tolerance."""
    assert abs(actual - expected) <= tolerance, f"{actual} != {expected} ± {tolerance}"
