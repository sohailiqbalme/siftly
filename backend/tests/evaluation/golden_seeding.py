# m10_evaluation — seed golden-fixture companies into a test database.
#
# One file, one job: load a Step 5 golden fixture (real 10-K statement items
# and recorded closes, hand-calculated expected values) into canonical rows,
# then run the real pipeline — validate, calculate metrics, evaluate risk
# rules, build the report — so the question set, the fault set and the
# timing harness all ask about stored results, never about a live model.
#
# Reference date: 2025-03-01, after the latest derived filing date
# (latest period end 2024-12-31 + 45 days = 2025-02-14 — the fixtures
# record the filing, not its date, so filed_at is derived the same way
# the golden tests derive it) and well inside the 400-day staleness
# window (VAL-009). The date is stated in the evaluation report too.

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy.orm import Session

from app.modules.m2_validation.api import validate_company
from app.modules.m2_validation.models import (
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PriceBarRow,
)
from app.modules.m3_analysis.api import calculate_and_persist_metrics
from app.modules.m4_risk.api import evaluate_and_persist_rules
from app.modules.m6_evidence.api import build_and_persist_report

# The reference date validation is run against (see the module header).
REFERENCE_DATE = date(2025, 3, 1)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "m3_golden"

# Companies seeded for the question set and the timing runs. The four
# Technology companies give comparison questions the 3 peers M5 needs
# (MIN_PEERS = 3); JNJ and JPM add two more sectors.
QUESTION_COMPANIES: tuple[str, ...] = ("aapl", "msft", "nvda", "googl", "jnj", "jpm")


def seed_golden_company(db: Session, ticker: str) -> str:
    """Seed one golden-fixture company (rows only, no pipeline yet)."""
    fixture = json.loads((GOLDEN_DIR / f"{ticker}.json").read_text(encoding="utf-8"))
    company = fixture["company"]
    company_id = str(company["company_id"])
    db.add(
        CompanyRow(
            id=company_id,
            name=str(company["name"]),
            sector=str(company["sector"]),
            market_code=str(company["market_code"]),
            fiscal_year_end_month=int(company["fiscal_year_end_month"]),
            external_ids=dict(company.get("external_ids", {})),
        )
    )
    db.add(
        InstrumentRow(
            id=f"{company_id}:instr",
            company_id=company_id,
            ticker=ticker.upper(),
            exchange_mic="XNAS",
            currency="USD",
        )
    )
    for period in fixture["periods"]:
        period_end = date.fromisoformat(period["period_end"])
        db.add(
            FinancialStatementRow(
                id=f"{company_id}:{period_end.isoformat()}",
                company_id=company_id,
                filing_type="10-K",
                period_end=period_end,
                period_type="annual",
                currency="USD",
                provider="SEC_EDGAR",
                filing_reference=str(period["filing"]["accession"]),
                filed_at=datetime.combine(
                    period_end + timedelta(days=45), datetime.min.time(), tzinfo=UTC
                ),
                items={key: str(value) for key, value in period["items"].items()},
            )
        )
    for entry in fixture["prices"]:
        close = Decimal(str(entry["close"]))
        trade_date = date.fromisoformat(entry["trade_date"])
        db.add(
            PriceBarRow(
                id=f"{company_id}:price:{trade_date.isoformat()}",
                instrument_id=f"{company_id}:instr",
                company_id=company_id,
                trade_date=trade_date,
                currency="USD",
                open=close,
                high=close,
                low=close,
                close=close,
                volume=0,
                provider="NASDAQ",
            )
        )
    return company_id


def seed_evaluation_companies(
    db: Session, tickers: tuple[str, ...] = QUESTION_COMPANIES
) -> dict[str, str]:
    """Seed the market, the exchange and the companies, then run the pipeline.

    Every company must validate clean (``passed`` is True); a company that
    does not validate is a broken fixture, not a skipped question — the
    assert fails loudly here instead of silently shrinking the set.
    """
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    company_ids = {ticker: seed_golden_company(db, ticker) for ticker in tickers}
    db.commit()
    for company_id in company_ids.values():
        report = validate_company(db, company_id, reference_date=REFERENCE_DATE)
        assert report.passed is True, f"{company_id} failed validation: {report.flags}"
        calculate_and_persist_metrics(db, company_id)
        evaluate_and_persist_rules(db, company_id)
        build_and_persist_report(db, company_id)
    return company_ids
