#!/usr/bin/env python3
"""Run the deterministic assistant path over the benchmark questions.

One job: produce a recorded answer sheet from this system's own
deterministic path — the real assistant (`ask_question`: classifier,
scope guard, cited drafts, claim verifier) over the 10 golden
companies seeded into a throwaway database. No LLM is called; the
answers are the deterministic templates the product shows when no
model draft verifies. Nothing here generates an answer for any other
model.

Disclosed harness choices (also in docs/benchmark/README.md):

- The golden fixtures store money and share counts in millions. The
  seed scales those two families by 1,000,000 so stored values are in
  USD / shares, as production EDGAR ingestion stores them; ratios are
  unchanged and money metrics then read in true USD. Fixture files
  are not modified. `dividends_per_share` is already per-share and is
  not scaled.
- The assistant is asked with the company selected, as in the
  product. The company is resolved from the ticker in the question's
  company column against the seeded universe; a company outside that
  universe is recorded as not available, in those words, instead of
  being asked against the wrong company.
- Urdu questions are asked with language ``ur``; all others ``en``.

Usage (from the repo root):

    cd backend && uv run python ../docs/benchmark/run_deterministic.py
"""

from __future__ import annotations

import csv
import json
import re
import sys
import tempfile
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from alembic import command  # noqa: E402
from app.contracts.auth import User  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.db import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.m2_validation.api import validate_company  # noqa: E402
from app.modules.m2_validation.models import (  # noqa: E402
    CompanyRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
    PriceBarRow,
)
from app.modules.m3_analysis.api import calculate_and_persist_metrics  # noqa: E402
from app.modules.m4_risk.api import evaluate_and_persist_rules  # noqa: E402
from app.modules.m6_evidence.api import build_and_persist_report  # noqa: E402
from app.modules.m8_assistant.api import ask_question  # noqa: E402

GOLDEN_DIR = REPO_ROOT / "backend" / "tests" / "fixtures" / "m3_golden"
TICKERS = ("aapl", "amzn", "bac", "cat", "ge", "googl", "jnj", "jpm", "msft", "nvda")
REFERENCE_DATE = date(2025, 3, 1)
SCALE = Decimal(1_000_000)
# Per-share values are already in USD; everything else in the fixture
# items is money or share counts in millions.
UNSCALED_ITEMS = frozenset({"dividends_per_share"})
# A test account for the throwaway database, never a real person.
BENCH_USER_EMAIL = "benchmark-user@example.com"
BENCH_USER_PASSWORD = "benchmark-test-password-1"  # noqa: S105 - test-only


def _scaled_items(items: dict[str, object]) -> dict[str, str]:
    return {
        key: str(Decimal(str(value)) if key in UNSCALED_ITEMS else Decimal(str(value)) * SCALE)
        for key, value in items.items()
    }


def _seed(db: Session) -> dict[str, str]:
    """Seed the 10 golden companies and run the real pipeline."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    company_ids: dict[str, str] = {}
    for ticker in TICKERS:
        fixture = json.loads((GOLDEN_DIR / f"{ticker}.json").read_text(encoding="utf-8"))
        company = fixture["company"]
        company_id = str(company["company_id"])
        company_ids[ticker.upper()] = company_id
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
                    items=_scaled_items(period["items"]),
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
    db.commit()
    for company_id in company_ids.values():
        report = validate_company(db, company_id, reference_date=REFERENCE_DATE)
        if report.passed is not True:
            raise RuntimeError(f"{company_id} failed validation: {report.flags}")
        calculate_and_persist_metrics(db, company_id)
        evaluate_and_persist_rules(db, company_id)
        build_and_persist_report(db, company_id)
    return company_ids


def main() -> int:
    questions_path = Path(__file__).with_name("questions.csv")
    with questions_path.open(newline="", encoding="utf-8") as handle:
        questions = list(csv.DictReader(handle))
    out_path = Path(__file__).with_name("results") / "deterministic_answer_sheet.csv"
    out_path.parent.mkdir(exist_ok=True)
    today = datetime.now(UTC).date().isoformat()

    with tempfile.TemporaryDirectory() as tmp:
        db_url = f"sqlite:///{Path(tmp) / 'benchmark.db'}"
        settings.database_url = db_url
        command.upgrade(Config(str(REPO_ROOT / "backend" / "alembic.ini")), "head")
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        app = create_app()

        def _override_db():  # type: ignore[no-untyped-def]
            with session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = _override_db
        with TestClient(app) as client:
            with session_factory() as db:
                company_ids = _seed(db)
            registered = client.post(
                "/api/v1/auth/register",
                json={
                    "name": "Benchmark User",
                    "email": BENCH_USER_EMAIL,
                    "password": BENCH_USER_PASSWORD,
                },
            )
            if registered.status_code != 201:
                raise RuntimeError(f"register failed: {registered.status_code} {registered.text}")
            user = User(**registered.json()["user"])
            rows = []
            with session_factory() as db:
                for question in questions:
                    match = re.search(r"\(([A-Z]+)\)", question["company"])
                    ticker = match.group(1) if match else ""
                    company_id = company_ids.get(ticker)
                    if company_id is None:
                        answer_text = (
                            "Not available: this company is not in the seeded "
                            "evidence universe, so no verified figure is available."
                        )
                    else:
                        answer = ask_question(
                            db,
                            user,
                            company_id,
                            question["question"],
                            language=question["language"],
                        )
                        answer_text = answer.answer.answer_text
                    rows.append(
                        {
                            "question_id": question["id"],
                            "model_name": "deterministic-assistant",
                            "model_version": "night-run-1",
                            "date": today,
                            "tools_enabled": "verified_evidence+verifier",
                            "answer_text": answer_text,
                        }
                    )
        engine.dispose()
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} answers to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
