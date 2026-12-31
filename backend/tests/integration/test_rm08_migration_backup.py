"""RM-08 disposable-database tests (P02-027..030) on SQLite + Alembic.

PostgreSQL is unavailable in this VM (no psql/docker), so these run the
real Alembic chain on disposable SQLite files: clean upgrade, upgrade
of a pre-0016 database with a legacy snapshot row (explicit-unknown
backfill), backup/restore of a frozen snapshot, and rollback.
"""

import json
import shutil
import sqlite3
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.core.config import settings

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
LEGACY_JSON = json.dumps({"report_id": "legacy-1", "provenance": None})


def _cfg(monkeypatch: pytest.MonkeyPatch, db_file: Path) -> Config:
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{db_file}")
    return Config(str(BACKEND_DIR / "alembic.ini"))


def _seed_company_and_report(db_file: Path, *, with_integrity: bool) -> None:
    conn = sqlite3.connect(db_file)
    conn.execute(
        "INSERT INTO companies (id, name, sector, market_code, fiscal_year_end_month,"
        " external_ids, created_at) VALUES ('comp-test','Test','Tech','US',9,'{}',"
        " '2024-10-15 12:00:00')"
    )
    if with_integrity:
        conn.execute(
            "INSERT INTO reports (id, company_id, report_json, created_at,"
            " integrity_hash, provenance_state) VALUES ('legacy-1','comp-test',?,"
            " '2024-10-15 12:00:00', NULL, 'unknown')",
            (LEGACY_JSON,),
        )
    else:
        conn.execute(
            "INSERT INTO reports (id, company_id, report_json, created_at)"
            " VALUES ('legacy-1','comp-test',?,'2024-10-15 12:00:00')",
            (LEGACY_JSON,),
        )
    conn.commit()
    conn.close()


def test_migration_up_on_clean_disposable_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P02-027: clean disposable DB upgrades to head with RM-08 columns."""
    db_file = tmp_path / "clean.db"
    command.upgrade(_cfg(monkeypatch, db_file), "head")
    engine = create_engine(f"sqlite:///{db_file}")
    cols = {c["name"] for c in inspect(engine).get_columns("reports")}
    assert {"integrity_hash", "provenance_state"} <= cols
    engine.dispose()


def test_migration_up_on_upgraded_db_backfills_explicit_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P02-028/026: pre-0016 legacy row -> unknown + NULL hash, not invented."""
    db_file = tmp_path / "upgraded.db"
    cfg = _cfg(monkeypatch, db_file)
    command.upgrade(cfg, "0015_assistant_history_optional_company")
    _seed_company_and_report(db_file, with_integrity=False)
    command.upgrade(cfg, "head")
    conn = sqlite3.connect(db_file)
    row = conn.execute(
        "SELECT integrity_hash, provenance_state, report_json FROM reports WHERE id='legacy-1'"
    ).fetchone()
    conn.close()
    assert row[0] is None
    assert row[1] == "unknown"
    assert json.loads(row[2]) == {"report_id": "legacy-1", "provenance": None}


def test_backup_restore_with_frozen_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P02-029: backup file restores the frozen snapshot byte-identically."""
    db_file = tmp_path / "live.db"
    cfg = _cfg(monkeypatch, db_file)
    command.upgrade(cfg, "head")
    _seed_company_and_report(db_file, with_integrity=True)
    backup = tmp_path / "backup.db"
    source = sqlite3.connect(db_file)
    dest = sqlite3.connect(backup)
    source.backup(dest)
    dest.close()
    source.close()
    restored = tmp_path / "restored.db"
    shutil.copyfile(backup, restored)
    conn = sqlite3.connect(restored)
    row = conn.execute(
        "SELECT report_json, provenance_state FROM reports WHERE id='legacy-1'"
    ).fetchone()
    conn.close()
    assert row == (LEGACY_JSON, "unknown")


def test_rollback_downgrade_keeps_snapshot_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P02-030: downgrade to 0015 drops columns, snapshot JSON survives."""
    db_file = tmp_path / "rollback.db"
    cfg = _cfg(monkeypatch, db_file)
    command.upgrade(cfg, "head")
    _seed_company_and_report(db_file, with_integrity=True)
    command.downgrade(cfg, "0015_assistant_history_optional_company")
    engine = create_engine(f"sqlite:///{db_file}")
    cols = {c["name"] for c in inspect(engine).get_columns("reports")}
    assert "integrity_hash" not in cols and "provenance_state" not in cols
    with engine.connect() as conn:
        row = conn.execute(text("SELECT report_json FROM reports WHERE id='legacy-1'")).fetchone()
    assert row is not None and json.loads(row[0])["report_id"] == "legacy-1"
    engine.dispose()
    # And re-upgrade (roll-forward) works on the rolled-back database.
    command.upgrade(cfg, "head")
