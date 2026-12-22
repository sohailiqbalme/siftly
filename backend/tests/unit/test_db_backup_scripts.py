"""Unit tests for scripts/db_backup.py + backup/restore CLIs (FR-24.4).

SQLite round-trips run for real on temp files. Postgres paths are
tested with a faked subprocess so no server (and no real password) is
needed: the password must travel via PGPASSWORD only, never in argv.
"""

import importlib.util
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"


def _load_db_backup() -> ModuleType:
    spec = importlib.util.spec_from_file_location("db_backup", SCRIPTS_DIR / "db_backup.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("db_backup", module)
    spec.loader.exec_module(module)
    return module


db_backup = _load_db_backup()
BackupError = db_backup.BackupError


def _make_sqlite_db(path: Path, value: str = "original") -> str:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE probe (id INTEGER PRIMARY KEY, value TEXT)")
    conn.execute("INSERT INTO probe (value) VALUES (?)", (value,))
    conn.commit()
    conn.close()
    return f"sqlite:///{path}"


def _read_value(path: Path) -> str:
    conn = sqlite3.connect(path)
    row = conn.execute("SELECT value FROM probe WHERE id = 1").fetchone()
    conn.close()
    assert row is not None
    return str(row[0])


def test_sqlite_backup_and_restore_round_trip(tmp_path: Path) -> None:
    db_path = tmp_path / "app.db"
    url = _make_sqlite_db(db_path)

    result = db_backup.backup_database(url, tmp_path / "backups")
    assert result.kind == "sqlite"
    assert result.path.is_file()
    assert result.manifest_path.is_file()
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["sha256"] == result.sha256
    assert manifest["kind"] == "sqlite"
    # No URL, path, or credential material in the manifest.
    assert set(manifest) == {
        "format_version",
        "kind",
        "filename",
        "created_at",
        "sha256",
        "size_bytes",
    }
    assert str(db_path) not in json.dumps(manifest)

    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE probe SET value = 'changed'")
    conn.commit()
    conn.close()

    # Refuses to overwrite without force; force keeps a safety copy.
    with pytest.raises(BackupError, match="--force"):
        db_backup.restore_database(url, result.path)
    restored = db_backup.restore_database(url, result.path, force=True)
    assert _read_value(db_path) == "original"
    assert restored.safety_copy is not None
    assert _read_value(restored.safety_copy) == "changed"
    assert restored.warnings == ()


def test_restore_to_new_sqlite_file_needs_no_force(tmp_path: Path) -> None:
    url = _make_sqlite_db(tmp_path / "app.db")
    result = db_backup.backup_database(url, tmp_path / "backups")
    target = tmp_path / "restored.db"
    restored = db_backup.restore_database(f"sqlite:///{target}", result.path)
    assert restored.safety_copy is None
    assert _read_value(target) == "original"


def test_tampered_backup_is_refused_by_checksum(tmp_path: Path) -> None:
    url = _make_sqlite_db(tmp_path / "app.db")
    result = db_backup.backup_database(url, tmp_path / "backups")
    with result.path.open("ab") as handle:
        handle.write(b"tamper")
    with pytest.raises(BackupError, match="checksum"):
        db_backup.restore_database(url, result.path, force=True)


def test_kind_mismatch_and_non_sqlite_backup_are_refused(tmp_path: Path) -> None:
    url = _make_sqlite_db(tmp_path / "app.db")
    result = db_backup.backup_database(url, tmp_path / "backups")
    # SQLite backup into a Postgres target: manifest kind check refuses
    # before any pg_restore could run.
    with pytest.raises(BackupError, match="does not match"):
        db_backup.restore_database(
            "postgresql://user:secret@localhost:5432/app", result.path, force=True
        )
    # A text file is not a SQLite backup.
    bogus = tmp_path / "bogus.sqlite3"
    bogus.write_text("not a database", encoding="utf-8")
    with pytest.raises(BackupError, match="not a SQLite"):
        db_backup.restore_database(url, bogus, force=True)


def test_backup_of_missing_sqlite_file_fails_cleanly(tmp_path: Path) -> None:
    with pytest.raises(BackupError, match="does not exist"):
        db_backup.backup_database(f"sqlite:///{tmp_path / 'missing.db'}", tmp_path / "backups")
    assert list((tmp_path / "backups").glob("backup-*")) == []


def test_parse_database_url_rejects_memory_and_unknown_schemes() -> None:
    with pytest.raises(BackupError, match="in-memory"):
        db_backup.parse_database_url("sqlite:///:memory:")
    with pytest.raises(BackupError, match="Unsupported"):
        db_backup.parse_database_url("mysql://user:secret@localhost/app")
    with pytest.raises(BackupError, match="empty"):
        db_backup.parse_database_url("  ")
    parsed = db_backup.parse_database_url("postgresql+psycopg://u:p%40ss@db:5433/app")
    assert (parsed.kind, parsed.host, parsed.port, parsed.user, parsed.database) == (
        "postgresql",
        "db",
        5433,
        "u",
        "app",
    )
    assert "p@ss" not in repr(parsed)


def test_postgres_backup_uses_pg_dump_with_password_only_in_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append({"argv": argv, **kwargs})
        out_file = Path(argv[argv.index("--file") + 1])
        out_file.write_bytes(b"PGDMP-fake-archive")
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(db_backup.shutil, "which", lambda tool: f"/usr/bin/{tool}")
    monkeypatch.setattr(db_backup.subprocess, "run", fake_run)

    result = db_backup.backup_database(
        "postgresql://fyp_user:topsecret@db:5432/fyp_db", tmp_path / "backups"
    )
    assert result.kind == "postgresql"
    assert result.path.suffix == ".dump"
    argv = calls[0]["argv"]
    assert argv[0].endswith("pg_dump")
    assert "--format=custom" in argv
    assert "topsecret" not in " ".join(argv)
    assert calls[0]["env"]["PGPASSWORD"] == "topsecret"
    assert "topsecret" not in result.manifest_path.read_text(encoding="utf-8")


def test_postgres_restore_requires_force_and_custom_format(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dump = tmp_path / "backup.dump"
    dump.write_bytes(b"PGDMP-fake-archive")
    url = "postgresql://fyp_user:topsecret@db:5432/fyp_db"
    with pytest.raises(BackupError, match="--force"):
        db_backup.restore_database(url, dump)

    calls: list[list[str]] = []

    def fake_run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(argv)
        assert kwargs["env"]["PGPASSWORD"] == "topsecret"
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(db_backup.shutil, "which", lambda tool: f"/usr/bin/{tool}")
    monkeypatch.setattr(db_backup.subprocess, "run", fake_run)
    restored = db_backup.restore_database(url, dump, force=True)
    assert restored.kind == "postgresql"
    assert restored.warnings  # no manifest next to this dump
    assert calls[0][0].endswith("pg_restore")
    assert "--clean" in calls[0] and "--single-transaction" in calls[0]
    assert "topsecret" not in " ".join(calls[0])

    plain = tmp_path / "plain.sql"
    plain.write_text("SELECT 1;", encoding="utf-8")
    with pytest.raises(BackupError, match="custom-format"):
        db_backup.restore_database(url, plain, force=True)


def test_missing_pg_dump_is_a_clear_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db_backup.shutil, "which", lambda tool: None)
    with pytest.raises(BackupError, match="pg_dump was not found"):
        db_backup.backup_database(
            "postgresql://fyp_user:secret@db:5432/fyp_db", tmp_path / "backups"
        )
    assert list((tmp_path / "backups").glob("backup-*")) == []


def test_cli_self_test_and_sqlite_round_trip(tmp_path: Path) -> None:
    self_test = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "backup_db.py"), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert self_test.returncode == 0, self_test.stderr
    assert "self-test passed" in self_test.stdout

    db_path = tmp_path / "cli.db"
    url = _make_sqlite_db(db_path, value="cli-original")
    backup = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "backup_db.py"),
            "--database-url",
            url,
            "--output-dir",
            str(tmp_path / "backups"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert backup.returncode == 0, backup.stderr
    backup_file = next((tmp_path / "backups").glob("backup-*.sqlite3"))

    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE probe SET value = 'cli-changed'")
    conn.commit()
    conn.close()

    refused = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "restore_db.py"),
            str(backup_file),
            "--database-url",
            url,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert refused.returncode == 2
    assert _read_value(db_path) == "cli-changed"

    restored = subprocess.run(
        [
            sys.executable,
            str(SCRIPTS_DIR / "restore_db.py"),
            str(backup_file),
            "--database-url",
            url,
            "--force",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert restored.returncode == 0, restored.stderr
    assert _read_value(db_path) == "cli-original"
    assert "safety copy" in restored.stdout
