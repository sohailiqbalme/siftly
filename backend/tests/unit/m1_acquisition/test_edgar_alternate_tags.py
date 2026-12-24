"""Alternate same-line XBRL tags, unit and period selection (night run T1).

All payloads here are SYNTHETIC and labelled as such: they prove the parser
mechanics, and are unverified against a real filing. No golden fixture value
is changed by these tests; the golden companies' missing lines stay missing
because their filings do not report those lines (D9(b): store as reported,
never derive).
"""

from collections.abc import Generator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.canonical import FinancialStatement
from app.core.config import settings
from app.modules.m1_acquisition import repository
from app.modules.m1_acquisition.domain.edgar_parser import parse_submissions_and_facts
from tests.fixtures.edgar_synthetic_fixtures import make_synthetic_submissions

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]
ACCN_K = "0000000001-26-000010"
ACCN_Q = "0000000001-26-000007"


def _fact(
    accn: str,
    end: str,
    val: object,
    start: str | None = None,
) -> dict[str, object]:
    fact: dict[str, object] = {"accn": accn, "end": end, "val": val}
    if start is not None:
        fact["start"] = start
    return fact


def _parse(
    facts: dict[str, object],
    *,
    currency: str = "USD",
) -> tuple[dict[str, FinancialStatement], list[str]]:
    submissions = make_synthetic_submissions(
        name="Synthetic Alternate Tag Corp",
        sic_description="Technology",
        fiscal_year_end="1231",
        recent_filings=[
            ("10-K", "2026-02-15", "2025-12-31", ACCN_K),
            ("10-Q", "2025-08-10", "2025-06-30", ACCN_Q),
        ],
    )
    _company, _instrument, statements, flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="TEST",
        submissions_payload=submissions,
        facts_payload={"facts": facts},
        currency=currency,
    )
    return {stmt.filing_type: stmt for stmt in statements}, [flag.code for flag in flags]


def _annual(facts: dict[str, object], *, currency: str = "USD") -> FinancialStatement:
    statements, _codes = _parse(facts, currency=currency)
    return statements["10-K"]


def test_dividends_paid_common_stock_tag_wins_over_total() -> None:
    """Synthetic, unverified against filing: common-stock line is the numerator."""
    stmt = _annual(
        {
            "us-gaap": {
                "PaymentsOfDividends": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 120, "2025-01-01")]}
                },
                "PaymentsOfDividendsCommonStock": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 100, "2025-01-01")]}
                },
            }
        }
    )
    assert stmt.items["dividends_paid"] == Decimal("100")
    assert stmt.item_sources["dividends_paid"] == "us-gaap:PaymentsOfDividendsCommonStock"


def test_dividends_paid_total_tag_alone_and_missing_tag() -> None:
    """Synthetic, unverified against filing: total alone is used; absent stays absent."""
    stmt = _annual(
        {
            "us-gaap": {
                "PaymentsOfDividends": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 120, "2025-01-01")]}
                }
            }
        }
    )
    assert stmt.items["dividends_paid"] == Decimal("120")
    assert stmt.item_sources["dividends_paid"] == "us-gaap:PaymentsOfDividends"

    empty = _annual({"us-gaap": {}})
    assert "dividends_paid" not in empty.items


def test_dividends_paid_negative_fact_fails_closed() -> None:
    """Synthetic, unverified against filing: a negative outflow is not stored."""
    statements, codes = _parse(
        {
            "us-gaap": {
                "PaymentsOfDividendsCommonStock": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", -100, "2025-01-01")]}
                }
            }
        }
    )
    assert "dividends_paid" not in statements["10-K"].items
    assert "NEGATIVE_CASH_OUTFLOW_FACT" in codes


def test_cost_of_goods_sold_alternate_and_aggregate_wins() -> None:
    """Synthetic, unverified against filing: goods-only name fills the same line."""
    stmt = _annual(
        {
            "us-gaap": {
                "CostOfGoodsSold": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 600, "2025-01-01")]}
                }
            }
        }
    )
    assert stmt.items["cost_of_goods_sold"] == Decimal("600")
    assert stmt.item_sources["cost_of_goods_sold"] == "us-gaap:CostOfGoodsSold"

    both = _annual(
        {
            "us-gaap": {
                "CostOfGoodsSold": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 600, "2025-01-01")]}
                },
                "CostOfRevenue": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 650, "2025-01-01")]}
                },
            }
        }
    )
    assert both.items["cost_of_goods_sold"] == Decimal("650")
    assert both.item_sources["cost_of_goods_sold"] == "us-gaap:CostOfRevenue"


def test_ifrs_same_line_tags_fill_canonical_items() -> None:
    """Synthetic, unverified against filing: ifrs-full names for the same lines."""
    stmt = _annual(
        {
            "ifrs-full": {
                "Revenue": {"units": {"USD": [_fact(ACCN_K, "2025-12-31", 1000, "2025-01-01")]}},
                "ProfitLossFromOperatingActivities": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 200, "2025-01-01")]}
                },
                "CurrentAssets": {"units": {"USD": [_fact(ACCN_K, "2025-12-31", 500)]}},
                "Inventories": {"units": {"USD": [_fact(ACCN_K, "2025-12-31", 150)]}},
                "CashFlowsFromUsedInOperatingActivities": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 180, "2025-01-01")]}
                },
                "NumberOfSharesOutstanding": {
                    "units": {"shares": [_fact(ACCN_K, "2025-12-31", 10000000)]}
                },
            }
        }
    )
    assert stmt.items["revenue"] == Decimal("1000")
    assert stmt.item_sources["revenue"] == "ifrs-full:Revenue"
    assert stmt.items["operating_income"] == Decimal("200")
    assert stmt.items["current_assets"] == Decimal("500")
    assert stmt.items["inventory"] == Decimal("150")
    assert stmt.items["operating_cash_flow"] == Decimal("180")
    assert stmt.items["shares_outstanding"] == Decimal("10000000")


def test_wrong_unit_facts_are_never_used() -> None:
    """Synthetic, unverified against filing: same unit only, never converted."""
    stmt = _annual(
        {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "pure": [_fact(ACCN_K, "2025-12-31", 9, "2025-01-01")],
                        "EUR": [_fact(ACCN_K, "2025-12-31", 900, "2025-01-01")],
                    }
                },
                "CommonStockSharesOutstanding": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 123)]}
                },
                "CommonStockDividendsPerShareDeclared": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 2, "2025-01-01")]}
                },
            }
        }
    )
    assert "revenue" not in stmt.items
    assert "shares_outstanding" not in stmt.items
    assert "dividends_per_share" not in stmt.items


def test_annual_statement_takes_annual_duration_not_quarter() -> None:
    """Synthetic, unverified against filing: same period only on a 10-K."""
    stmt = _annual(
        {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            _fact(ACCN_K, "2025-12-31", 300, "2025-10-01"),
                            _fact(ACCN_K, "2025-12-31", 1000, "2025-01-01"),
                        ]
                    }
                }
            }
        }
    )
    assert stmt.items["revenue"] == Decimal("1000")

    quarter_only = _annual(
        {
            "us-gaap": {
                "Revenues": {"units": {"USD": [_fact(ACCN_K, "2025-12-31", 300, "2025-10-01")]}}
            }
        }
    )
    assert "revenue" not in quarter_only.items


def test_quarterly_income_takes_quarter_and_cash_flow_takes_year_to_date() -> None:
    """AUD-007: standalone quarter cash flow is preferred over YTD when the
    filer reports both; YTD is only kept (labelled cumulative) otherwise."""
    statements, _codes = _parse(
        {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            _fact(ACCN_Q, "2025-06-30", 900, "2025-01-01"),
                            _fact(ACCN_Q, "2025-06-30", 500, "2025-04-01"),
                        ]
                    }
                },
                "NetCashProvidedByUsedInOperatingActivities": {
                    "units": {
                        "USD": [
                            _fact(ACCN_Q, "2025-06-30", 80, "2025-04-01"),
                            _fact(ACCN_Q, "2025-06-30", 150, "2025-01-01"),
                        ]
                    }
                },
            }
        }
    )
    quarterly = statements["10-Q"]
    assert quarterly.items["revenue"] == Decimal("500")
    assert quarterly.items["operating_cash_flow"] == Decimal("80")
    assert quarterly.item_durations["operating_cash_flow"].kind == "quarterly"


def test_instant_item_rejects_duration_fact() -> None:
    """Synthetic, unverified against filing: balance-sheet lines are instant."""
    stmt = _annual(
        {
            "us-gaap": {
                "Assets": {"units": {"USD": [_fact(ACCN_K, "2025-12-31", 5000, "2025-01-01")]}}
            }
        }
    )
    assert "total_assets" not in stmt.items


def test_conflicting_same_tag_values_fail_closed() -> None:
    """Synthetic, unverified against filing: a tie with two values is omitted."""
    statements, codes = _parse(
        {
            "us-gaap": {
                "GrossProfit": {
                    "units": {
                        "USD": [
                            _fact(ACCN_K, "2025-12-31", 400, "2025-01-01"),
                            _fact(ACCN_K, "2025-12-31", 410, "2025-01-01"),
                        ]
                    }
                }
            }
        }
    )
    assert "gross_profit" not in statements["10-K"].items
    assert "CONFLICTING_XBRL_FACT" in codes

    same_value = _annual(
        {
            "us-gaap": {
                "GrossProfit": {
                    "units": {
                        "USD": [
                            _fact(ACCN_K, "2025-12-31", 400, "2025-01-01"),
                            _fact(ACCN_K, "2025-12-31", 400, "2025-01-01"),
                        ]
                    }
                }
            }
        }
    )
    assert same_value.items["gross_profit"] == Decimal("400")


def test_gross_profit_is_never_derived_from_revenue_minus_cost() -> None:
    """Synthetic, unverified against filing: D9(b) — no GrossProfit tag, no item."""
    stmt = _annual(
        {
            "us-gaap": {
                "Revenues": {"units": {"USD": [_fact(ACCN_K, "2025-12-31", 1000, "2025-01-01")]}},
                "CostOfRevenue": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 600, "2025-01-01")]}
                },
            }
        }
    )
    assert stmt.items["revenue"] == Decimal("1000")
    assert "gross_profit" not in stmt.items


def test_narrower_tags_are_not_relabelled_as_the_canonical_line() -> None:
    """Synthetic, unverified against filing: depreciation-only is not D&A."""
    stmt = _annual(
        {
            "us-gaap": {
                "Depreciation": {"units": {"USD": [_fact(ACCN_K, "2025-12-31", 40, "2025-01-01")]}},
                "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities": {
                    "units": {"USD": [_fact(ACCN_K, "2025-12-31", 700)]}
                },
            }
        }
    )
    assert "depreciation_and_amortisation" not in stmt.items
    assert "long_term_debt" not in stmt.items


@pytest.fixture
def migrated_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session (exercises migration 0007)."""
    db_url = f"sqlite:///{tmp_path / 'alternate_tags.db'}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        yield db
    engine.dispose()


def test_item_sources_round_trip_through_storage(migrated_session: Session) -> None:
    """Synthetic, unverified against filing: provenance survives insert + read."""
    from app.contracts.canonical import Company

    repository.upsert_company(
        migrated_session,
        Company(
            company_id="sec:0000000001",
            name="Synthetic Alternate Tag Corp",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=12,
            external_ids={"sec_cik": "0000000001", "ticker": "TEST"},
        ),
    )
    statement = FinancialStatement(
        statement_id="sec:0000000001:10-K:2025-12-31",
        company_id="sec:0000000001",
        filing_type="10-K",
        period_end=datetime(2025, 12, 31, tzinfo=UTC).date(),
        period_type="annual",
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=ACCN_K,
        filed_at=datetime(2026, 2, 15, tzinfo=UTC),
        items={"dividends_paid": Decimal("100")},
        item_sources={"dividends_paid": "us-gaap:PaymentsOfDividendsCommonStock"},
    )
    assert repository.insert_statements_if_absent(migrated_session, [statement]) == (1, 0)
    migrated_session.commit()
    loaded = repository.list_statements_for_company(migrated_session, "sec:0000000001")
    assert len(loaded) == 1
    assert loaded[0].items["dividends_paid"] == Decimal("100")
    assert loaded[0].item_sources == {"dividends_paid": "us-gaap:PaymentsOfDividendsCommonStock"}
