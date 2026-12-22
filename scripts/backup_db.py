#!/usr/bin/env python3
"""Back up the local database (Postgres via pg_dump, or SQLite file).

Usage (from the repo root; DATABASE_URL comes from the environment):

    DATABASE_URL=postgresql://... python3 scripts/backup_db.py
    DATABASE_URL=sqlite:////path/to/app.db python3 scripts/backup_db.py --output-dir backups
    python3 scripts/backup_db.py --self-test

The URL is never printed. Backups contain password hashes and personal
data: keep the output directory out of Git and copy backups off this
machine. See docs/07-delivery/deployment.md for the full runbook.
Exit codes: 0 = backup written, 2 = backup refused or failed.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db_backup import BackupError, backup_database, self_test


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: write one backup (or run the SQLite self-test)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", ""),
        help="Database URL (default: $DATABASE_URL). Never printed.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("backups"),
        help="Directory for the backup + manifest (default: ./backups).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Round-trip a throwaway SQLite database and exit.",
    )
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            print(self_test())
            return 0
        result = backup_database(args.database_url, args.output_dir)
    except BackupError as exc:
        print(f"backup failed: {exc}", file=sys.stderr)
        return 2
    print(f"backup written: {result.path} ({result.kind}, {result.size_bytes} bytes)")
    print(f"manifest: {result.manifest_path}")
    print(f"sha256: {result.sha256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
