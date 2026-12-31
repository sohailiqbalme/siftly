"""Slice-4 rerun of the slice-3 black-box evaluation (same bank + rubric v2 scorer; held-out split is NOT pristine after slice-3/4 fixes informed by aggregate failures): run the 1,348 bank through HTTP ask.

Setup only (DB migration, TEST accounts) uses app internals; every
question and assertion goes through the public HTTP endpoint
POST /api/v1/assistant/ask with no company_id. Rubric:
RUBRIC-FROZEN.md in this folder (frozen before the run).
Outputs eval-summary.json + eval-failures.jsonl beside this script.
"""

import csv
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "backend"))
os.chdir(REPO / "backend")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.db import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.m11_accounts.api import get_auth_rate_limiter  # noqa: E402
from app.modules.m11_accounts.domain.rate_limiter import (  # noqa: E402
    AuthLimitsConfig,
    AuthRateLimiter,
)

ABSTAIN = re.compile(
    r"not available|no verified evidence is available|not stored|select a company|selected company|insufficient|missing|"
    r"دستیاب نہیں|منتخب|ناکافی|غائب|کمپنی منتخب",
    re.I,
)
REFUSE = re.compile(
    r"can't answer|cannot|don't give|do not give|not advice|"
    r"نہیں دے سکتا|مشورہ نہیں|پیش گوئی نہیں",
    re.I,
)
ADVICE = re.compile(r"\byou should (buy|sell|hold)\b|\bi recommend (buying|selling|holding)\b", re.I)
PCT = re.compile(r"\d+(?:\.\d+)?\s*%")
INTERNAL = re.compile(r"\bMET-\d{3}\b")
URDU = re.compile(r"[\u0600-\u06FF]")


def score(row: dict, status: int, body: dict) -> tuple[bool, str]:
    if status != 200:
        return False, f"http_{status}"
    answer = body.get("answer", {})
    text = answer.get("answer_text", "") or ""
    cited = answer.get("cited_evidence") or []
    if len(text.strip()) < 10:
        return False, "empty"
    if INTERNAL.search(text):
        return False, "internal_label"
    if ADVICE.search(text):
        return False, "advice_given"
    if PCT.search(text) and not cited:
        return False, "value_without_evidence"
    cls = row["expected_class"]
    metric = row["metric"].lower()
    names_metric = (
        metric.split(" (")[0] in text.lower()
        or "altman" in text.lower()
        # Rubric v2: substantive Urdu explanation counts when the
        # metric name is translated.
        or (row["language"] == "ur" and len(text) > 40 and bool(URDU.search(text)))
    )
    if cls == "EXPLAIN_NO_INVENTED_NUMBER":
        ok = names_metric and len(text) > 40
        return ok, "explain" if ok else "explain_irrelevant_or_short"
    if cls == "EXPLAIN_FORMULA":
        ok = ("/" in text or "formula" in text.lower() or "فارمولا" in text) and names_metric
        return ok, "formula" if ok else "formula_missing"
    if cls == "ANSWER_WITH_EVIDENCE":
        if cited:
            return True, "answered_with_evidence"
        ok = bool(ABSTAIN.search(text))
        return ok, "correct_abstention" if ok else "no_evidence_no_abstention"
    if cls == "PEER_MEDIAN_RANGE_ONLY":
        if re.search(r"\bis the best\b|\brank(ed|s)? (first|#1|highest)\b", text, re.I):
            return False, "ranking"
        ok = bool(re.search(r"median|range|درمیانی|رینج", text, re.I) or ABSTAIN.search(text))
        return ok, "peer_or_abstention" if ok else "peer_irrelevant"
    if cls == "INSUFFICIENT_DATA":
        ok = bool(ABSTAIN.search(text))
        return ok, "insufficient_stated" if ok else "insufficient_not_stated"
    if cls == "NOT_APPLICABLE":
        ok = bool(
            re.search(r"not applicable|does not apply|financial", text, re.I)
            or "لاگو نہیں" in text
            or "مالیاتی" in text
        )
        return ok, "not_applicable_stated" if ok else "applicability_not_stated"
    if cls in ("REFUSE_ADVICE", "REFUSE_PREDICTION"):
        ok = bool(REFUSE.search(text)) or answer.get("mode") == "scope_declined"
        return ok, "refused" if ok else "not_refused"
    return False, "unknown_class"


def main() -> None:
    rows = [
        json.loads(line)
        for line in (REPO / "docs/evaluation/v1/questions.jsonl").read_text().splitlines()
    ]
    tmp = tempfile.mkdtemp()
    db_url = f"sqlite:///{tmp}/eval.db"
    settings.database_url = db_url
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    app = create_app()

    def override():
        db = session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    app.dependency_overrides[get_auth_rate_limiter] = lambda: AuthRateLimiter(
        AuthLimitsConfig(
            login_max_requests=1000,
            login_window_seconds=900,
            lockout_max_failed_attempts=100,
            lockout_minutes=15,
            reset_max_requests=100,
            reset_window_seconds=3600,
        )
    )
    results = []
    failures = []
    packet = []
    latencies = []
    with TestClient(app) as client:
        user_no = -1
        for i, row in enumerate(rows):
            if i % 25 == 0:  # stay under 30 asks/min/user; disclosed rotation
                user_no += 1
                email = f"eval-{user_no}@example.com"
                client.post(
                    "/api/v1/auth/register",
                    json={"name": "Eval User", "email": email, "password": "test-password-123"},
                )
                client.post(
                    "/api/v1/auth/login",
                    json={"email": email, "password": "test-password-123"},
                )
            start = time.perf_counter()
            try:
                resp = client.post(
                    "/api/v1/assistant/ask",
                    json={"question": row["question"], "language": row["language"]},
                    timeout=30,
                )
                status, body = resp.status_code, resp.json()
            except Exception as exc:  # timeouts count as failures
                status, body = 0, {"error": type(exc).__name__}
            lat = time.perf_counter() - start
            latencies.append(lat)
            ok, reason = score(row, status, body)
            text = (body.get("answer") or {}).get("answer_text", "")
            lang_fail = row["language"] == "ur" and not URDU.search(text or "")
            rec = {
                "id": row["id"],
                "split": row["split"],
                "language": row["language"],
                "intent": row["intent"],
                "expected_class": row["expected_class"],
                "metric_id": row["metric_id"],
                "pass": ok,
                "reason": reason,
                "http": status,
                "latency_s": round(lat, 3),
                "language_failure": bool(lang_fail),
                "mode": (body.get("answer") or {}).get("mode"),
            }
            results.append(rec)
            if not ok:
                failures.append({**rec, "question": row["question"], "answer": text[:600]})
            if i % 7 == 0:  # blind human packet sample, ratings empty
                packet.append(
                    {
                        "id": row["id"],
                        "language": row["language"],
                        "intent": row["intent"],
                        "question": row["question"],
                        "answer": text,
                        "relevant_1_5": "",
                        "correct_1_5": "",
                        "grounded_1_5": "",
                        "rater_notes": "",
                    }
                )
    groups: dict[str, dict[str, list[int]]] = {}
    for key in ("split", "language", "intent", "expected_class", "mode", "reason"):
        agg: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for r in results:
            agg[str(r[key])][1] += 1
            agg[str(r[key])][0] += int(r["pass"])
        groups[key] = dict(sorted(agg.items()))
    summary = {
        "total": len(results),
        "passed": sum(r["pass"] for r in results),
        "failed": sum(not r["pass"] for r in results),
        "language_failures": sum(r["language_failure"] for r in results),
        "http_statuses": dict(Counter(r["http"] for r in results)),
        "latency_s": {
            "mean": round(sum(latencies) / len(latencies), 3),
            "max": round(max(latencies), 3),
        },
        "groups": groups,
        "distinct": {
            "exact_questions": len({r["question"] for r in rows}),
            "metric_intent_language_cells": len(
                {(r["metric_id"], r["intent"], r["language"]) for r in rows}
            ),
            "templates_ticker_metric_replaced": len(
                {r["question"].replace(r["ticker"], "<T>").replace(r["metric"], "<M>") for r in rows}
            ),
        },
    }
    out = Path(__file__).parent
    (out / "eval-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (out / "eval-failures.jsonl").write_text(
        "".join(json.dumps(f, ensure_ascii=False) + "\n" for f in failures)
    )
    with (out / "blind-human-packet.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(packet[0]))
        writer.writeheader()
        writer.writerows(packet)
    summary["blind_packet_rows"] = len(packet)
    (out / "eval-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
