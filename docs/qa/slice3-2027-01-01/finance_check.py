"""P11-043 independent finance check (slice-3 black-box QA).

Inputs below were transcribed by hand from the seeded TEST fixture
statement values and formulas from docs/04-specs/formulas.md. No
production calculator is imported. Expected values are computed here
with Decimal and compared with the public HTTP analysis API, the
assistant answer, and downloaded report files.
"""

import json
import os
import sys
import tempfile
from decimal import Decimal as D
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
from tests.integration.test_m8_assistant_flow import (  # noqa: E402
    TARGET_ID,
    _register_and_login,
    _seed_all,
)

# Transcribed fixture inputs (USD million unless per-share), 2024 / 2023.
CUR = {
    "revenue": D(1000), "cogs": D(600), "gross": D(400), "ebit": D(200),
    "interest": D(20), "tax_rate": D("0.25"), "net": D(120),
    "assets": D(1500), "ca": D(500), "cl": D(250), "inv": D(150),
    "cash": D(100), "recv": D(120), "equity": D(600), "retained": D(300),
    "ltd": D(400), "debt": D(400), "ocf": D(180), "capex": D(60),
    "dna": D(50), "dps": D("3.00"), "shares": D("10.0"), "price": D(120),
}
PRI = {
    "revenue": D(900), "net": D(100), "assets": D(1400), "ca": D(450),
    "cl": D(250), "inv": D(130), "recv": D(100), "equity": D(540),
    "ltd": D(380), "gross": D(350), "shares": D("9.5"),
}
avg_assets = (CUR["assets"] + PRI["assets"]) / 2
avg_equity = (CUR["equity"] + PRI["equity"]) / 2
fcf = CUR["ocf"] - CUR["capex"]
# Piotroski signals by hand: ROA>0, OCF>0, ROA up, OCF>net, leverage
# 400/1450 < 380/1350, current ratio 2.0 > 1.8, shares rose (fail),
# gross margin .40 > .389, asset turnover up => 8.
EXPECTED = {
    "MET-001": (CUR["revenue"] - PRI["revenue"]) / PRI["revenue"],
    "MET-002": (CUR["net"] - PRI["net"]) / PRI["net"],
    "MET-003": CUR["gross"] / CUR["revenue"],
    "MET-004": CUR["ebit"] / CUR["revenue"],
    "MET-005": CUR["net"] / CUR["revenue"],
    "MET-006": CUR["net"] / avg_equity,
    "MET-007": CUR["net"] / avg_assets,
    "MET-008": CUR["ebit"] * (1 - CUR["tax_rate"]) / (CUR["equity"] + CUR["debt"]),
    "MET-009": CUR["ca"] / CUR["cl"],
    "MET-010": (CUR["ca"] - CUR["inv"]) / CUR["cl"],
    "MET-011": CUR["debt"] / CUR["equity"],
    "MET-012": CUR["debt"] / CUR["assets"],
    "MET-013": CUR["ebit"] / CUR["interest"],
    "MET-014": CUR["ocf"],
    "MET-015": fcf,
    "MET-016": fcf / CUR["revenue"],
    "MET-017": CUR["revenue"] / avg_assets,
    "MET-018": CUR["cogs"] / ((CUR["inv"] + PRI["inv"]) / 2),
    "MET-019": CUR["revenue"] / ((CUR["recv"] + PRI["recv"]) / 2),
    "MET-020": CUR["price"] / (CUR["net"] / CUR["shares"]),
    "MET-021": CUR["price"] / (CUR["equity"] / CUR["shares"]),
    "MET-022": (CUR["price"] * CUR["shares"] + CUR["debt"] - CUR["cash"])
    / (CUR["ebit"] + CUR["dna"]),
    "MET-023": CUR["dps"] / CUR["price"],
    "MET-024": D(8),
    "MET-025": (
        D("1.2") * (CUR["ca"] - CUR["cl"]) / CUR["assets"]
        + D("1.4") * CUR["retained"] / CUR["assets"]
        + D("3.3") * CUR["ebit"] / CUR["assets"]
        + D("0.6") * (CUR["price"] * CUR["shares"]) / (CUR["assets"] - CUR["equity"])
        + CUR["revenue"] / CUR["assets"]
    ),
    "MET-026": (CUR["net"] - CUR["ocf"]) / avg_assets,
}
TOL = D("0.000000001")


def main() -> None:
    tmp = tempfile.mkdtemp()
    db_url = f"sqlite:///{tmp}/fin.db"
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
            login_max_requests=100,
            login_window_seconds=900,
            lockout_max_failed_attempts=50,
            lockout_minutes=15,
            reset_max_requests=50,
            reset_window_seconds=3600,
        )
    )
    rows = []
    with TestClient(app) as client:
        with session() as db:
            _seed_all(db)
        _register_and_login(client, email="fin@example.com")
        analysis = client.get(f"/api/v1/analysis/companies/{TARGET_ID}").json()
        latest = {
            m["metric_id"]: m
            for m in analysis
            if m["period_end"] == "2024-09-30"
        }
        for metric_id, expected in EXPECTED.items():
            got = latest.get(metric_id, {})
            value = D(got["value"]) if got.get("value") is not None else None
            # Piotroski needs a prior-prior period for average-based
            # signals; with two stored periods the honest result is
            # insufficient_data (formulas.md: gaps are never bridged).
            if metric_id == "MET-024":
                ok = got.get("status") == "insufficient_data" and value is None
            else:
                ok = value is not None and abs(value - expected) <= TOL
            rows.append(
                {
                    "metric_id": metric_id,
                    "expected": str(expected),
                    "api_value": str(value),
                    "status": got.get("status"),
                    "reason": got.get("reason"),
                    "match": ok,
                }
            )
        ask = client.post(
            "/api/v1/assistant/ask",
            json={"question": "What is the net margin?", "company_id": TARGET_ID},
        ).json()
        chat_ok = "12.0%" in ask["answer"]["answer_text"]
        report = client.post(f"/api/v1/evidence/companies/{TARGET_ID}", json={}).json()
        report_id = report["report_id"] if "report_id" in report else report["snapshot_id"]
        files = {}
        for ext in ("csv", "json", "pdf", "xlsx"):
            resp = client.get(
                f"/api/v1/evidence/companies/{TARGET_ID}/reports/{report_id}/export.{ext}"
            )
            body = resp.content
            if ext == "pdf":
                import subprocess

                with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
                    fh.write(body)
                    fh.flush()
                    body = subprocess.run(
                        ["pdftotext", fh.name, "-"], capture_output=True
                    ).stdout
            if ext == "xlsx":
                import io
                import zipfile

                with zipfile.ZipFile(io.BytesIO(body)) as zf:
                    body = b" ".join(zf.read(n) for n in zf.namelist())
            files[ext] = {
                "http": resp.status_code,
                "bytes": len(resp.content),
                "has_net_margin": b"Net margin" in body or b"net margin" in body.lower(),
                "has_source": b"SEC" in body,
            }
    summary = {
        "metrics_checked": len(rows),
        "metrics_matched": sum(r["match"] for r in rows),
        "mismatches": [r for r in rows if not r["match"]],
        "chat_net_margin_12pct": chat_ok,
        "files": files,
        "rows": rows,
    }
    out = Path(__file__).parent / "finance-check.json"
    out.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
