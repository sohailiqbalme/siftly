"""Local database backup/restore core (FR-24.4): Postgres and SQLite.

Used by scripts/backup_db.py and scripts/restore_db.py. Rules:

- The database URL (which contains the password) is never printed,
  logged, written to the manifest, or passed as a command argument.
  Postgres tools receive the password through the PGPASSWORD
  environment variable only.
- A backup is written to a temporary file first and renamed into
  place only when complete, with owner-only permissions (0600),
  because a backup contains password hashes and personal data.
- Every backup gets a `<file>.manifest.json` sidecar with its SHA-256;
  restore verifies the checksum when a manifest is present and
  refuses a tampered or truncated file.
- SQLite uses the SQLite online-backup API (consistent even with WAL),
  not a raw file copy of a live database.
- Restoring over an existing SQLite file keeps a timestamped
  pre-restore safety copy. Postgres restore is destructive
  (`pg_restore --clean`) and always requires explicit force.

This is local tooling only: no schedule, no off-site copy, and no
hosted staging exist yet (see docs/07-delivery/deployment.md).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

MANIFEST_SUFFIX = ".manifest.json"
_PG_DUMP_TIMEOUT_SECONDS = 3600


class BackupError(Exception):
    """A backup or restore could not be completed safely."""


@dataclass(frozen=True)
class ParsedDatabase:
    """A parsed DATABASE_URL. The password is excluded from repr."""

    kind: str  # "postgresql" | "sqlite"
    sqlite_path: Path | None = None
    host: str = "localhost"
    port: int = 5432
    user: str = ""
    database: str = ""
    password: str = field(default="", repr=False)


@dataclass(frozen=True)
class BackupResult:
    """One completed backup file plus its checksum manifest."""

    path: Path
    manifest_path: Path
    kind: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class RestoreResult:
    """One completed restore; `safety_copy` is the pre-restore SQLite copy."""

    kind: str
    safety_copy: Path | None
    warnings: tuple[str, ...]


def parse_database_url(database_url: str) -> ParsedDatabase:
    """Parse a SQLAlchemy-style DATABASE_URL without ever echoing it back."""
    url = database_url.strip()
    if not url:
        raise BackupError("DATABASE_URL is empty; set it or pass --database-url.")
    scheme = url.split("://", 1)[0].lower() if "://" in url else ""
    if scheme == "sqlite":
        return _parse_sqlite_url(url)
    if scheme in ("postgresql", "postgresql+psycopg", "postgres"):
        return _parse_postgres_url(url)
    raise BackupError(
        "Unsupported DATABASE_URL scheme (expected postgresql:// or sqlite:///)."
    )


def _parse_sqlite_url(url: str) -> ParsedDatabase:
    rest = url[len("sqlite://") :]
    if "?" in rest:
        raise BackupError(
            "SQLite DATABASE_URL query parameters are not supported here."
        )
    if rest == "/:memory:" or rest == ":memory:":
        raise BackupError("An in-memory SQLite database cannot be backed up.")
    if not rest.startswith("/"):
        raise BackupError("SQLite DATABASE_URL must look like sqlite:///<path>.")
    # sqlite:///relative.db -> relative.db ; sqlite:////abs/path.db -> /abs/path.db
    path_text = unquote(rest[1:])
    if not path_text:
        raise BackupError("SQLite DATABASE_URL has no file path.")
    return ParsedDatabase(kind="sqlite", sqlite_path=Path(path_text))


def _parse_postgres_url(url: str) -> ParsedDatabase:
    parsed = urlparse(url)
    database = unquote(parsed.path.lstrip("/"))
    if not database:
        raise BackupError("Postgres DATABASE_URL has no database name.")
    return ParsedDatabase(
        kind="postgresql",
        host=parsed.hostname or "localhost",
        port=parsed.port or 5432,
        user=unquote(parsed.username or ""),
        database=database,
        password=unquote(parsed.password or ""),
    )


def sha256_file(path: Path) -> str:
    """SHA-256 hex digest of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _timestamp(now: datetime | None = None) -> str:
    moment = now or datetime.now(UTC)
    return moment.strftime("%Y%m%d-%H%M%S")


def _unique_backup_path(
    output_dir: Path, kind: str, now: datetime | None = None
) -> Path:
    suffix = ".dump" if kind == "postgresql" else ".sqlite3"
    base = f"backup-{_timestamp(now)}"
    candidate = output_dir / f"{base}{suffix}"
    counter = 2
    while candidate.exists() or Path(str(candidate) + MANIFEST_SUFFIX).exists():
        candidate = output_dir / f"{base}-{counter}{suffix}"
        counter += 1
    return candidate


def _restrict_permissions(path: Path) -> None:
    try:
        path.chmod(0o600)
    except OSError:
        pass  # best effort on filesystems without POSIX modes


def _sqlite_connect_readonly(path: Path) -> sqlite3.Connection:
    uri = "file:" + quote(str(path.resolve())) + "?mode=ro"
    return sqlite3.connect(uri, uri=True)


def _sqlite_backup_to(source: Path, destination: Path) -> None:
    """Copy a SQLite database with the online-backup API and verify it."""
    source_conn = _sqlite_connect_readonly(source)
    try:
        dest_conn = sqlite3.connect(destination)
        try:
            source_conn.backup(dest_conn)
            row = dest_conn.execute("PRAGMA integrity_check").fetchone()
            if row is None or row[0] != "ok":
                raise BackupError("SQLite backup failed its integrity check; not kept.")
        finally:
            dest_conn.close()
    finally:
        source_conn.close()


def _check_sqlite_file(path: Path) -> None:
    """Refuse a restore source that is not a healthy SQLite database."""
    with path.open("rb") as handle:
        header = handle.read(16)
    if header != b"SQLite format 3\x00":
        raise BackupError("Backup file is not a SQLite database; restore refused.")
    conn = _sqlite_connect_readonly(path)
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.DatabaseError as exc:
        raise BackupError("Backup file is not a readable SQLite database.") from exc
    finally:
        conn.close()
    if row is None or row[0] != "ok":
        raise BackupError(
            "Backup file failed its SQLite integrity check; restore refused."
        )


def _postgres_env(parsed: ParsedDatabase) -> dict[str, str]:
    env = dict(os.environ)
    if parsed.password:
        env["PGPASSWORD"] = parsed.password
    else:
        env.pop("PGPASSWORD", None)
    return env


def _scrub(text: str, parsed: ParsedDatabase) -> str:
    if parsed.password:
        text = text.replace(parsed.password, "***")
    return text.strip()[-500:]


def _run_postgres_tool(tool: str, args: list[str], parsed: ParsedDatabase) -> None:
    executable = shutil.which(tool)
    if executable is None:
        raise BackupError(
            f"{tool} was not found on PATH. Install the PostgreSQL client "
            "tools (matching the server major version) and retry."
        )
    try:
        completed = subprocess.run(
            [executable, *args],
            env=_postgres_env(parsed),
            capture_output=True,
            text=True,
            timeout=_PG_DUMP_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise BackupError(f"{tool} timed out; no backup was kept.") from exc
    if completed.returncode != 0:
        detail = _scrub(completed.stderr or completed.stdout, parsed)
        raise BackupError(f"{tool} failed (exit {completed.returncode}): {detail}")


def _postgres_connection_args(parsed: ParsedDatabase) -> list[str]:
    args = ["--host", parsed.host, "--port", str(parsed.port)]
    if parsed.user:
        args += ["--username", parsed.user]
    return args


def backup_database(
    database_url: str,
    output_dir: Path,
    *,
    now: datetime | None = None,
) -> BackupResult:
    """Back up the database at `database_url` into `output_dir`."""
    parsed = parse_database_url(database_url)
    output_dir.mkdir(parents=True, exist_ok=True)
    final_path = _unique_backup_path(output_dir, parsed.kind, now)
    fd, temp_name = tempfile.mkstemp(dir=output_dir, prefix=".backup-", suffix=".tmp")
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        if parsed.kind == "sqlite":
            assert parsed.sqlite_path is not None
            if not parsed.sqlite_path.is_file():
                raise BackupError(
                    f"SQLite database file does not exist: {parsed.sqlite_path}"
                )
            temp_path.unlink()  # sqlite3 creates the destination itself
            _sqlite_backup_to(parsed.sqlite_path, temp_path)
        else:
            _run_postgres_tool(
                "pg_dump",
                [
                    "--format=custom",
                    "--no-owner",
                    "--no-privileges",
                    *_postgres_connection_args(parsed),
                    "--dbname",
                    parsed.database,
                    "--file",
                    str(temp_path),
                ],
                parsed,
            )
        if not temp_path.is_file() or temp_path.stat().st_size == 0:
            raise BackupError("Backup produced an empty file; not kept.")
        _restrict_permissions(temp_path)
        os.replace(temp_path, final_path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    digest = sha256_file(final_path)
    manifest_path = Path(str(final_path) + MANIFEST_SUFFIX)
    manifest = {
        "format_version": 1,
        "kind": parsed.kind,
        "filename": final_path.name,
        "created_at": (now or datetime.now(UTC)).isoformat(),
        "sha256": digest,
        "size_bytes": final_path.stat().st_size,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _restrict_permissions(manifest_path)
    return BackupResult(
        path=final_path,
        manifest_path=manifest_path,
        kind=parsed.kind,
        sha256=digest,
        size_bytes=final_path.stat().st_size,
    )


def _verify_manifest(backup_path: Path, target_kind: str) -> tuple[str, ...]:
    manifest_path = Path(str(backup_path) + MANIFEST_SUFFIX)
    if not manifest_path.is_file():
        return ("No checksum manifest found; restoring without checksum verification.",)
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupError("Checksum manifest is unreadable; restore refused.") from exc
    if manifest.get("kind") != target_kind:
        raise BackupError(
            f"Backup kind ({manifest.get('kind')!r}) does not match the target "
            f"database kind ({target_kind!r}); restore refused."
        )
    expected = manifest.get("sha256")
    if not isinstance(expected, str) or sha256_file(backup_path) != expected:
        raise BackupError(
            "Backup checksum does not match its manifest; restore refused."
        )
    return ()


def _restore_sqlite(
    parsed: ParsedDatabase, backup_path: Path, *, force: bool
) -> Path | None:
    assert parsed.sqlite_path is not None
    target = parsed.sqlite_path
    _check_sqlite_file(backup_path)
    safety_copy: Path | None = None
    if target.exists():
        if not force:
            raise BackupError(
                f"Target already exists: {target}. Re-run with --force to replace it "
                "(a pre-restore safety copy is kept)."
            )
        safety_copy = target.with_name(f"{target.name}.pre-restore-{_timestamp()}")
        counter = 2
        while safety_copy.exists():
            safety_copy = target.with_name(
                f"{target.name}.pre-restore-{_timestamp()}-{counter}"
            )
            counter += 1
        _sqlite_backup_to(target, safety_copy)
        _restrict_permissions(safety_copy)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=target.parent, prefix=".restore-", suffix=".tmp"
    )
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        temp_path.unlink()
        _sqlite_backup_to(backup_path, temp_path)
        _restrict_permissions(temp_path)
        # Stale WAL/SHM files belong to the replaced database; move them
        # aside with the safety copy instead of letting SQLite replay
        # them over the restored file. Stop the app before restoring.
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(target) + suffix)
            if sidecar.exists():
                sidecar.replace(Path(str(safety_copy or target) + suffix + ".old"))
        os.replace(temp_path, target)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    return safety_copy


def _restore_postgres(
    parsed: ParsedDatabase, backup_path: Path, *, force: bool
) -> None:
    if not force:
        raise BackupError(
            "Postgres restore replaces existing objects (pg_restore --clean). "
            "Take a fresh backup first, then re-run with --force."
        )
    with backup_path.open("rb") as handle:
        magic = handle.read(5)
    if magic != b"PGDMP":
        raise BackupError(
            "Backup file is not a pg_dump custom-format archive; restore refused."
        )
    _run_postgres_tool(
        "pg_restore",
        [
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            "--single-transaction",
            *_postgres_connection_args(parsed),
            "--dbname",
            parsed.database,
            str(backup_path),
        ],
        parsed,
    )


def restore_database(
    database_url: str,
    backup_path: Path,
    *,
    force: bool = False,
) -> RestoreResult:
    """Restore `backup_path` into the database at `database_url`."""
    parsed = parse_database_url(database_url)
    if not backup_path.is_file() or backup_path.stat().st_size == 0:
        raise BackupError(f"Backup file does not exist or is empty: {backup_path}")
    warnings = _verify_manifest(backup_path, parsed.kind)
    if parsed.kind == "sqlite":
        safety_copy = _restore_sqlite(parsed, backup_path, force=force)
        return RestoreResult(
            kind=parsed.kind, safety_copy=safety_copy, warnings=warnings
        )
    _restore_postgres(parsed, backup_path, force=force)
    return RestoreResult(kind=parsed.kind, safety_copy=None, warnings=warnings)


def self_test() -> str:
    """Round-trip a throwaway SQLite database: backup, mutate, restore, verify."""
    with tempfile.TemporaryDirectory(prefix="db-backup-selftest-") as tmp:
        root = Path(tmp)
        db_path = root / "selftest.db"
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE probe (id INTEGER PRIMARY KEY, value TEXT)")
        conn.execute("INSERT INTO probe (value) VALUES ('before-backup')")
        conn.commit()
        conn.close()

        url = f"sqlite:///{db_path}"
        result = backup_database(url, root / "backups")

        conn = sqlite3.connect(db_path)
        conn.execute("UPDATE probe SET value = 'after-backup'")
        conn.commit()
        conn.close()

        try:
            restore_database(url, result.path)  # must refuse without force
        except BackupError:
            pass
        else:
            raise BackupError(
                "Self-test failed: restore without --force was not refused."
            )

        restored = restore_database(url, result.path, force=True)
        conn = sqlite3.connect(db_path)
        row = conn.execute("SELECT value FROM probe WHERE id = 1").fetchone()
        conn.close()
        if row is None or row[0] != "before-backup":
            raise BackupError(
                "Self-test failed: restored value does not match the backup."
            )
        if restored.safety_copy is None or not restored.safety_copy.is_file():
            raise BackupError("Self-test failed: no pre-restore safety copy was kept.")
    return "SQLite backup/restore self-test passed (backup, refuse, restore, verify)."
