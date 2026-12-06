"""Unit tests for M11 create_admin operator CLI (Decision D2)."""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from alembic import command
from app.core.config import settings
from app.modules.m11_accounts import create_admin, repository

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]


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
