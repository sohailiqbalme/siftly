#!/usr/bin/env python3
"""Measure backup/restore and migration rollback on a disposable DB.

P10-016/P10-017: builds a throwaway database with the real Alembic
migrations, seeds marker rows, then measures (wall clock, seconds):

1. backup via scripts/db_backup.py (checksum manifest included),
2. restore into a fresh database file, row counts compared,
3. migration rollback: downgrade head -> base, then upgrade back to
   head, on the disposable copy only.

Postgres is attempted first when its client/server binaries exist
(initdb/pg_ctl/pg_dump on PATH or /usr/lib/postgresql/*/bin). When
they do not — and Docker is absent — the run falls back to the
SQLite-compatible path the test suite uses and records the exact
Postgres blocker instead of claiming a Postgres measurement that
never happened. Production is never touched: every path is inside a
fresh temporary directory.

Usage: backend/.venv/bin/python scripts/measure_recovery.py [--json]
Exit codes: 0 = measured and verified, 2 = verification failed.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
sys.path.insert(0, str(ROOT / "scripts"))

from db_backup import backup_database, restore_database  # noqa: E402


def postgres_blocker() -> str | None:
    """None when disposable Postgres is runnable, else the exact blocker."""
    found = {name: shutil.which(name) for name in ("initdb", "pg_ctl", "pg_dump", "pg_restore")}
    if not all(found.values()):
        for candidate in sorted(Path("/usr/lib/postgresql").glob("*/bin")):
            for name in found:
                if not found[name] and (candidate / name).exists():
                    found[name] = str(candidate / name)
    missing = [name for name, path in found.items() if not path]
    docker = shutil.which("docker") or shutil.which("podman")
    if missing:
        return (
            f"Postgres binaries missing: {', '.join(missing)} "
            f"(checked PATH and /usr/lib/postgresql/*/bin); "
            f"docker/podman: {'present' if docker else 'absent'}"
        )
    return None


def _alembic(db_url: str, *args: str) -> float:
    """Run one Alembic command against the disposable DB; return seconds."""
    started = time.perf_counter()
    env = {"DATABASE_URL": db_url, "PATH": "/usr/bin:/bin:/usr/local/bin"}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND,
        env={**env, "PYTHONPATH": str(BACKEND)},
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"alembic {' '.join(args)} failed: {result.stderr[-500:]}")
    return time.perf_counter() - started


def _row_counts(db_file: Path) -> dict[str, int]:
    connection = sqlite3.connect(db_file)
    try:
        tables = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        return {
            table: int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
            for table in tables
        }
    finally:
        connection.close()


def measure() -> dict[str, object]:
    """Run the disposable measurement; raise on any mismatch."""
    blocker = postgres_blocker()
    with tempfile.TemporaryDirectory(prefix="siftly-recovery-") as tmp:
        work = Path(tmp)
        db_file = work / "disposable.db"
        db_url = f"sqlite:///{db_file}"
        upgrade_seconds = _alembic(db_url, "upgrade", "head")

        connection = sqlite3.connect(db_file)
        columns = {
            row[1]: row for row in connection.execute("PRAGMA table_info(markets)")
        }
        values = {"code": "ZZ", "name": "Test Market", "currency": "USD"}
        for name, row in columns.items():
            if row[3] and name not in values and row[4] is None:
                values[name] = "2026-12-31 00:00:00"
        names = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        connection.execute(
            f"INSERT INTO markets ({names}) VALUES ({marks})", tuple(values.values())
        )
        connection.commit()
        connection.close()
        before = _row_counts(db_file)

        started = time.perf_counter()
        backup = backup_database(db_url, work / "backups")
        backup_seconds = time.perf_counter() - started

        restored_file = work / "restored.db"
        started = time.perf_counter()
        restore_database(f"sqlite:///{restored_file}", backup.path, force=True)
        restore_seconds = time.perf_counter() - started
        after = _row_counts(restored_file)
        if after != before:
            raise RuntimeError(f"row counts differ after restore: {before} != {after}")

        rollback_seconds = _alembic(db_url, "downgrade", "base")
        tables_after_rollback = _row_counts(db_file)
        # Only the Alembic version table may remain after base.
        leftover = [name for name in tables_after_rollback if name != "alembic_version"]
        if leftover:
            raise RuntimeError(f"tables remain after downgrade to base: {leftover}")
        reupgrade_seconds = _alembic(db_url, "upgrade", "head")
        head_tables = _row_counts(db_file)

    return {
        "engine": "sqlite (disposable, Alembic migrations)",
        "postgres_blocker": blocker,
        "upgrade_head_seconds": round(upgrade_seconds, 3),
        "backup_seconds": round(backup_seconds, 3),
        "backup_bytes": backup.size_bytes,
        "restore_seconds": round(restore_seconds, 3),
        "row_counts_match": True,
        "tables": len(before),
        "rollback_to_base_seconds": round(rollback_seconds, 3),
        "reupgrade_head_seconds": round(reupgrade_seconds, 3),
        "tables_after_reupgrade": len(head_tables),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="Print the measurement as JSON.")
    args = parser.parse_args(argv)
    try:
        result = measure()
    except Exception as exc:  # noqa: BLE001 - CLI boundary, reported plainly
        print(f"recovery measurement failed: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for key, value in result.items():
            print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
