#!/usr/bin/env python3
"""Restore a backup written by scripts/backup_db.py.

Usage (from the repo root; stop the backend first):

    DATABASE_URL=postgresql://... python3 scripts/restore_db.py backups/backup-....dump --force
    DATABASE_URL=sqlite:////path/to/app.db python3 scripts/restore_db.py backups/backup-....sqlite3 --force

The checksum manifest is verified when present. SQLite restore keeps
a pre-restore safety copy next to the target; Postgres restore runs
pg_restore --clean inside one transaction and always needs --force.
The URL is never printed. See docs/07-delivery/deployment.md.
Exit codes: 0 = restored, 2 = restore refused or failed.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db_backup import BackupError, restore_database


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: restore one backup file."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("backup_file", type=Path, help="Backup file from backup_db.py.")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", ""),
        help="Target database URL (default: $DATABASE_URL). Never printed.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace the existing database (required for Postgres; "
        "for SQLite when the target file exists).",
    )
    args = parser.parse_args(argv)
    try:
        result = restore_database(args.database_url, args.backup_file, force=args.force)
    except BackupError as exc:
        print(f"restore failed: {exc}", file=sys.stderr)
        return 2
    for warning in result.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(f"restored {args.backup_file} into the {result.kind} database.")
    if result.safety_copy is not None:
        print(f"pre-restore safety copy kept at: {result.safety_copy}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
