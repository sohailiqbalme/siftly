"""Evidence discloses the exact source tag per reported line (night run T1).

Synthetic statement, unverified against a filing: the point is that an
alternate same-line XBRL tag is visible in the metric Evidence trace.
"""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.contracts.canonical import Company, FinancialStatement
from app.modules.m3_analysis.domain.engine import calculate_company_metrics

pytestmark = pytest.mark.unit


def test_evidence_inputs_name_the_source_tag_for_each_line() -> None:
    company = Company(
        company_id="sec:0000000001",
        name="Synthetic Evidence Corp",
        sector="Technology",
        market_code="US",
        fiscal_year_end_month=12,
        external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
    )
    statement = FinancialStatement(
        statement_id="sec:0000000001:10-K:2025-12-31",
        company_id=company.company_id,
        filing_type="10-K",
        period_end=date(2025, 12, 31),
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference="0000000001-26-000010",
        filed_at=datetime(2026, 2, 15, tzinfo=UTC),
        items={
            "revenue": Decimal("1000"),
            "gross_profit": Decimal("400"),
            "cost_of_goods_sold": Decimal("600"),
        },
        item_sources={
            "revenue": "ifrs-full:Revenue",
            "gross_profit": "us-gaap:GrossProfit",
            "cost_of_goods_sold": "us-gaap:CostOfGoodsSold",
        },
    )
    results = calculate_company_metrics(company, [statement], [])
    gross_margin = next(result for result in results if result.metric_id == "MET-003")
    assert gross_margin.status == "computed"
    assert gross_margin.value == Decimal("0.4")
    assert gross_margin.evidence.inputs["current.gross_profit_source"] == "us-gaap:GrossProfit"
    assert gross_margin.evidence.inputs["current.revenue_source"] == "ifrs-full:Revenue"
    assert (
        gross_margin.evidence.inputs["current.cost_of_goods_sold_source"]
        == "us-gaap:CostOfGoodsSold"
    )
