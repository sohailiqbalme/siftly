# m4_risk — unit tests for RULE-007 sales/cash divergence (FR-5).

from decimal import Decimal

import pytest

from app.modules.m4_risk.domain.rule_007_sales_cash_divergence import (
    evaluate_sales_cash_divergence,
)
from tests.unit.m4_risk.example_inputs import make_inputs

pytestmark = pytest.mark.unit


def _items(*, revenue: Decimal, cash: Decimal, receivables: Decimal) -> dict[str, Decimal]:
    """One period's statement items for RULE-007 tests."""
    return {
        "revenue": revenue,
        "operating_cash_flow": cash,
        "trade_receivables": receivables,
    }


def test_divergence_fires_when_revenue_rises_and_cash_falls() -> None:
    """RULE-007: revenue 900 -> 1000 and cash 160 -> 150 fires."""
    finding = evaluate_sales_cash_divergence(
        make_inputs(
            current_items=_items(
                revenue=Decimal("1000"), cash=Decimal("150"), receivables=Decimal("110")
            ),
            prior_items=_items(
                revenue=Decimal("900"), cash=Decimal("160"), receivables=Decimal("100")
            ),
        )
    )
    assert finding.rule_id == "RULE-007"
    assert finding.triggered is True
    assert "revenue rose from 900 to 1000" in finding.reason
    assert "operating cash flow fell from 160 to 150" in finding.reason


def test_divergence_fires_when_receivables_grow_faster_than_revenue() -> None:
    """RULE-007: receivables +50% vs revenue +11% fires even when cash rises."""
    finding = evaluate_sales_cash_divergence(
        make_inputs(
            current_items=_items(
                revenue=Decimal("1000"), cash=Decimal("180"), receivables=Decimal("150")
            ),
            prior_items=_items(
                revenue=Decimal("900"), cash=Decimal("160"), receivables=Decimal("100")
            ),
        )
    )
    assert finding.triggered is True
    assert "receivables grew by" in finding.reason
    assert "revenue grew by" in finding.reason


def test_divergence_growth_rates_are_in_the_evidence_inputs() -> None:
    """RULE-007: the growth rates the reason shows are carried in the Evidence.

    Found by the Step 12 evaluation (NFR-3 leg 1): the reason text shows
    "receivables grew by X while revenue grew by Y", so the Evidence
    record must carry X and Y — an answer shows no number without its
    cited backing (M8 invariant).
    """
    finding = evaluate_sales_cash_divergence(
        make_inputs(
            current_items=_items(
                revenue=Decimal("1000"), cash=Decimal("180"), receivables=Decimal("150")
            ),
            prior_items=_items(
                revenue=Decimal("900"), cash=Decimal("160"), receivables=Decimal("100")
            ),
        )
    )
    assert finding.triggered is True
    assert finding.evidence.inputs["revenue growth"] == str(Decimal("100") / Decimal("900"))
    assert finding.evidence.inputs["receivables growth"] == str(Decimal("50") / Decimal("100"))
    assert finding.evidence.inputs["revenue growth"] in finding.reason
    assert finding.evidence.inputs["receivables growth"] in finding.reason


def test_divergence_does_not_fire_when_nothing_diverges() -> None:
    """RULE-007: revenue and cash both rising, receivables slower, is a clean pass."""
    finding = evaluate_sales_cash_divergence(
        make_inputs(
            current_items=_items(
                revenue=Decimal("1000"), cash=Decimal("180"), receivables=Decimal("105")
            ),
            prior_items=_items(
                revenue=Decimal("900"), cash=Decimal("160"), receivables=Decimal("100")
            ),
        )
    )
    assert finding.label == "neutral_observation"
    assert finding.triggered is False


def test_divergence_equal_receivables_growth_does_not_fire() -> None:
    """RULE-007: receivables growing exactly as fast as revenue does not fire."""
    finding = evaluate_sales_cash_divergence(
        make_inputs(
            current_items=_items(
                revenue=Decimal("1000"), cash=Decimal("180"), receivables=Decimal("110")
            ),
            prior_items=_items(
                revenue=Decimal("900"), cash=Decimal("160"), receivables=Decimal("99")
            ),
        )
    )
    assert finding.triggered is False


def test_divergence_zero_prior_revenue_leaves_the_growth_leg_unjudged() -> None:
    """RULE-007: prior revenue of zero makes the growth leg unevaluable, not a guess."""
    finding = evaluate_sales_cash_divergence(
        make_inputs(
            current_items=_items(
                revenue=Decimal("1000"), cash=Decimal("180"), receivables=Decimal("110")
            ),
            prior_items=_items(
                revenue=Decimal("0"), cash=Decimal("160"), receivables=Decimal("100")
            ),
        )
    )
    assert finding.triggered is False
    assert "could not be judged" in finding.reason
    assert "prior-period value is zero" in finding.reason


def test_divergence_missing_receivables_is_insufficient_data() -> None:
    """AUD-010: missing receivables no longer suppresses the revenue-vs-cash
    leg — revenue rose and cash fell here, so the rule fires and names the
    receivables leg as not judged."""
    finding = evaluate_sales_cash_divergence(
        make_inputs(
            current_items={"revenue": Decimal("1000"), "operating_cash_flow": Decimal("150")},
            prior_items=_items(
                revenue=Decimal("900"), cash=Decimal("160"), receivables=Decimal("100")
            ),
        )
    )
    assert finding.label == "risk_finding"
    assert finding.triggered is True
    assert finding.status == "triggered"
    assert "revenue rose" in finding.reason
    assert "Not judged" in finding.reason
    assert "trade_receivables this period" in finding.reason
