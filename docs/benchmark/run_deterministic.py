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

import argparse
import csv
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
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
from app.modules.m7_explain_verify.api import deterministic_execution  # noqa: E402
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
RUNNER_VERSION = "3"
SCORER_VERSION = "2"  # keep in sync with score_answers.SCORER_VERSION
_PROVIDER_SETTING_FIELDS = (
    "gemini_api_key",
    "groq_api_key",
    "local_server_api_key",
    "twelve_data_api_key",
    "massive_api_key",
    "bls_api_key",
    "bea_api_key",
)


def _scaled_items(items: dict[str, object]) -> dict[str, str]:
    return {
        key: str(
            Decimal(str(value))
            if key in UNSCALED_ITEMS
            else Decimal(str(value)) * SCALE
        )
        for key, value in items.items()
    }


def _seed(db: Session) -> dict[str, str]:
    """Seed the 10 golden companies and run the real pipeline."""
    db.add(MarketRow(code="US", name="United States", currency="USD"))
    db.add(ExchangeRow(mic="XNAS", name="NASDAQ", market_code="US"))
    company_ids: dict[str, str] = {}
    for ticker in TICKERS:
        fixture = json.loads(
            (GOLDEN_DIR / f"{ticker}.json").read_text(encoding="utf-8")
        )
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


@contextmanager
def offline_network_guard() -> Iterator[None]:
    """Fail clearly if any code attempts network access (RM-02).

    Covers TCP connect, DNS resolution and UDP send paths, so a
    generative, speech or financial provider call cannot slip through
    a side channel; the failure names the benchmark isolation rule.
    """

    def blocked(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError(
            "offline benchmark attempted an external network request; "
            "deterministic benchmark isolation forbids provider calls"
        )

    patched = [
        (socket.socket, "connect"),
        (socket.socket, "connect_ex"),
        (socket.socket, "sendto"),
        (socket.socket, "sendmsg"),
        (socket, "create_connection"),
        (socket, "getaddrinfo"),
        (socket, "gethostbyname"),
    ]
    originals = [(obj, name, getattr(obj, name)) for obj, name in patched]
    for obj, name in patched:
        setattr(obj, name, blocked)
    try:
        yield
    finally:
        for obj, name, original in originals:
            setattr(obj, name, original)


@contextmanager
def provider_isolation() -> Iterator[None]:
    """Blank every provider credential in-process for the run (RM-02).

    Explicit configuration, not environment luck: even with dummy or
    real credentials in `.env`, the settings object the app reads has
    no Gemini/Groq/local/speech/financial key and no price provider
    for the duration of the benchmark. Original values are restored
    afterwards; `.env` itself is never read or edited here.
    """
    from pydantic import SecretStr

    saved = {field: getattr(settings, field) for field in _PROVIDER_SETTING_FIELDS}
    saved_price_provider = settings.price_provider
    for field in _PROVIDER_SETTING_FIELDS:
        setattr(settings, field, SecretStr(""))
    settings.price_provider = "none"
    try:
        yield
    finally:
        for field, value in saved.items():
            setattr(settings, field, value)
        settings.price_provider = saved_price_provider


def _checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_new(path: Path, data: bytes) -> None:
    """Install a complete file atomically and refuse to replace an old run.

    The bytes are written and fsynced under a temporary name in the
    same directory, then hard-linked into place: readers only ever
    see the complete file, and an existing history file makes the
    link fail instead of being overwritten.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _write_pair(out_path: Path, answer_bytes: bytes, metadata_bytes: bytes) -> None:
    """Write answers + metadata as one history record, or neither."""
    metadata_path = out_path.with_name(f"{out_path.stem}.metadata.json")
    _write_new(out_path, answer_bytes)
    try:
        _write_new(metadata_path, metadata_bytes)
    except BaseException:
        out_path.unlink(missing_ok=True)
        raise


def _load_questions(
    parser: argparse.ArgumentParser, path: Path
) -> list[dict[str, str]]:
    """Load and validate the question CSV, failing with a clear message."""
    if not path.is_file():
        parser.error(f"questions file not found: {path}")
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames or []
            if len(fieldnames) != len(set(fieldnames)):
                parser.error("question CSV has duplicate columns")
            required = {"id", "company", "question", "language"}
            if not required.issubset(fieldnames):
                parser.error(
                    f"question CSV requires columns: {', '.join(sorted(required))}"
                )
            questions = list(reader)
    except UnicodeDecodeError:
        parser.error(f"questions file is not valid UTF-8: {path}")
    except OSError as exc:
        parser.error(f"cannot read questions file {path}: {exc}")
    if not questions:
        parser.error("question CSV has no questions")
    for row in questions:
        if None in row or any(value is None for value in row.values()):
            parser.error("question CSV row has wrong number of fields")
        for field in ("id", "company", "question", "language"):
            if not row[field].strip():
                parser.error(f"question CSV row is missing {field}: {row.get('id')!r}")
        if row["language"] not in {"en", "ur"}:
            parser.error(f"question {row['id']} language must be en or ur")
    ids = [row["id"] for row in questions]
    if len(ids) != len(set(ids)):
        parser.error("question CSV must contain unique IDs")
    return questions


def _validate_out_path(
    parser: argparse.ArgumentParser, out_path: Path, questions_path: Path
) -> Path:
    """Validate the output path; history is never overwritten."""
    if out_path.suffix != ".csv":
        parser.error("--out must name a .csv file")
    if out_path.is_dir():
        parser.error("--out must name a CSV file, not a directory")
    if out_path.resolve() == questions_path.resolve():
        parser.error("--out must not overwrite the questions file")
    parent = out_path.parent
    if parent.exists() and not parent.is_dir():
        parser.error(f"--out parent is not a directory: {parent}")
    metadata_path = out_path.with_name(f"{out_path.stem}.metadata.json")
    if out_path.exists() or metadata_path.exists():
        parser.error(
            f"output already exists (history is never overwritten): {out_path}"
        )
    return metadata_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run the offline deterministic benchmark. No generative, speech "
            "or financial provider is called, even if credentials are "
            "configured; output history is never overwritten."
        )
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path(__file__).with_name("questions.csv"),
        help="question CSV path (UTF-8, unique ids)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="new answer-sheet CSV path (must not already exist)",
    )
    args = parser.parse_args(argv)
    questions_path = args.questions
    questions = _load_questions(parser, questions_path)
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    out_path = args.out or Path(__file__).with_name("results") / run_id / "answers.csv"
    _validate_out_path(parser, out_path, questions_path)
    today = datetime.now(UTC).date().isoformat()
    started = time.perf_counter()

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
        with (
            provider_isolation(),
            offline_network_guard(),
            deterministic_execution(),
            TestClient(app) as client,
        ):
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
                raise RuntimeError(
                    f"register failed: {registered.status_code} {registered.text}"
                )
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
                        answer_mode = "unavailable"
                    else:
                        answer = ask_question(
                            db,
                            user,
                            company_id,
                            question["question"],
                            language=question["language"],
                        )
                        answer_text = answer.answer.answer_text
                        answer_mode = answer.answer.mode
                        if answer_mode not in {
                            "deterministic_fallback",
                            "scope_declined",
                        }:
                            raise RuntimeError(
                                f"unexpected benchmark execution mode: {answer.answer.mode}"
                            )
                    rows.append(
                        {
                            "question_id": question["id"],
                            "model_name": "deterministic-assistant",
                            "model_version": f"deterministic-runner-{RUNNER_VERSION}",
                            "date": today,
                            "tools_enabled": "verified_evidence+verifier",
                            "execution_mode": "deterministic_only",
                            "answer_mode": answer_mode,
                            "answer_text": answer_text,
                        }
                    )
        engine.dispose()
    import io

    buffer = io.StringIO(newline="")
    with buffer as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        answer_bytes = handle.getvalue().encode("utf-8")
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    tree_state = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    fixture_hash = hashlib.sha256(
        "".join(_checksum(path) for path in sorted(GOLDEN_DIR.glob("*.json"))).encode()
    ).hexdigest()
    from collections import Counter

    metadata = {
        "git_revision": revision,
        "working_tree_clean": not bool(tree_state),
        "runner_version": RUNNER_VERSION,
        "scorer_version": SCORER_VERSION,
        "execution_mode": "deterministic_only",
        "answer_modes": dict(
            sorted(Counter(row["answer_mode"] for row in rows).items())
        ),
        "question_count": len(rows),
        "dataset_sha256": _checksum(questions_path),
        "fixture_sha256": fixture_hash,
        "model_adapter": "none",
        "duration_seconds": round(time.perf_counter() - started, 3),
        "provider_calls": 0,
        "tokens": 0,
        "direct_api_cost_usd": "0",
        "answer_sha256": hashlib.sha256(answer_bytes).hexdigest(),
    }
    _write_pair(
        out_path,
        answer_bytes,
        (json.dumps(metadata, indent=2) + "\n").encode("utf-8"),
    )
    print(f"wrote {len(rows)} answers to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
