"""Review Round 2 (D1) — m-T24: defensive None returns for a missing
snapshot row in the M5 and M6 repositories. Alembic-migrated SQLite DB.
"""

from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import settings
from app.modules.m5_peers import repository as m5_repository
from app.modules.m6_evidence import repository as m6_repository

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture
def repo_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[Session, None, None]:
    """Alembic-migrated SQLite session for repository None-return tests."""
    db_file = tmp_path / "m5_m6_repo_none.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with testing_session() as db:
        yield db
    engine.dispose()


def test_m5_list_latest_comparison_with_no_snapshot_is_none(repo_db: Session) -> None:
    """m-T24: no persisted comparison for a company returns None, not an error."""
    assert m5_repository.list_latest_comparison(repo_db, "comp-missing") is None


def test_m6_list_latest_report_with_no_snapshot_is_none(repo_db: Session) -> None:
    """m-T24: no persisted report for a company returns None, not an error."""
    assert m6_repository.list_latest_report(repo_db, "comp-missing") is None
