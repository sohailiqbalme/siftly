"""Unit tests for M11 create_admin operator CLI (Decision D2)."""

import getpass
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.modules.m11_accounts import create_admin, repository

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]


@pytest.fixture
def admin_cli_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[sessionmaker[Session], None, None]:
    """Alembic-migrated SQLite DB with create_admin.SessionLocal pointed at it."""
    db_file = tmp_path / "admin_cli_main.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(create_admin, "SessionLocal", testing_session)
    yield testing_session
    engine.dispose()


def test_create_admin_account_creates_verified_admin(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """create_admin CLI creates a single Admin account without automatic seeding."""
    db_file = tmp_path / "admin_cli.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(create_admin, "SessionLocal", testing_session)

    admin_id = create_admin.create_admin_account(
        name="Operator Admin",
        email="Admin@Example.com",
        password="AdminPassword123",
    )
    with testing_session() as db:
        row = repository.get_user_by_id(db, admin_id)
        assert row is not None
        assert row.role == "Admin"
        assert row.email_verified is True

    with pytest.raises(ValueError, match="already exists"):
        create_admin.create_admin_account(
            name="Dup",
            email="admin@example.com",
            password="AdminPassword123",
        )

    engine.dispose()


def test_create_admin_main_success_message(
    admin_cli_env: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """T6: main() with matching passwords prints the success message and returns 0."""
    del admin_cli_env
    passwords = iter(["AdminPassword123", "AdminPassword123"])
    monkeypatch.setattr(getpass, "getpass", lambda _prompt: next(passwords))

    exit_code = create_admin.main(["--name", "Operator", "--email", "op@example.com"])

    assert exit_code == 0
    assert "Created Admin account with id=" in capsys.readouterr().out


def test_create_admin_main_mismatched_passwords_returns_exit_1(
    admin_cli_env: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """T6: main() with mismatched passwords prints an error and returns 1."""
    del admin_cli_env
    passwords = iter(["AdminPassword123", "DifferentPassword123"])
    monkeypatch.setattr(getpass, "getpass", lambda _prompt: next(passwords))

    exit_code = create_admin.main(["--name", "Operator", "--email", "op2@example.com"])

    assert exit_code == 1
    assert "Passwords do not match." in capsys.readouterr().err


def test_create_admin_main_value_error_returns_exit_1(
    admin_cli_env: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """T6: main() maps create_admin_account ValueError (duplicate / weak password) to exit 1."""
    del admin_cli_env
    passwords = iter(
        ["AdminPassword123", "AdminPassword123", "AdminPassword123", "AdminPassword123"]
    )
    monkeypatch.setattr(getpass, "getpass", lambda _prompt: next(passwords))

    assert create_admin.main(["--name", "First", "--email", "dup@example.com"]) == 0
    capsys.readouterr()
    assert create_admin.main(["--name", "Second", "--email", "dup@example.com"]) == 1
    assert "already exists" in capsys.readouterr().err

    weak_passwords = iter(["short", "short"])
    monkeypatch.setattr(getpass, "getpass", lambda _prompt: next(weak_passwords))
    assert create_admin.main(["--name", "Weak", "--email", "weak@example.com"]) == 1
    assert "minimum policy" in capsys.readouterr().err


def test_create_admin_account_rejects_blank_name_and_email() -> None:
    """m-T26: the CLI validation error fires before any database work."""
    with pytest.raises(ValueError, match="Valid name and email"):
        create_admin.create_admin_account(
            name="   ", email="admin@example.com", password="AdminPassword123"
        )
    with pytest.raises(ValueError, match="Valid name and email"):
        create_admin.create_admin_account(
            name="Admin", email="not-an-email", password="AdminPassword123"
        )


def test_create_admin_module_main_exits_zero_on_help() -> None:
    """m-T26: the __main__ SystemExit path runs (argparse --help exits 0)."""
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "app.modules.m11_accounts.create_admin", "--help"],
        cwd=str(BACKEND_DIR),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0
    assert "Create an Admin account" in result.stdout
