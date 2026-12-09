"""Unit tests for core.db engine/session dependency."""

from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core import db as db_module

pytestmark = pytest.mark.unit


def test_get_db_yields_session_then_closes_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T38: the real get_db dependency yields a working session and closes it afterwards."""
    engine = create_engine(
        f"sqlite:///{tmp_path / 'db_dep.db'}",
        connect_args={"check_same_thread": False},
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(db_module, "SessionLocal", testing_session)

    gen = db_module.get_db()
    session = next(gen)
    assert session.execute(text("SELECT 1")).scalar_one() == 1
    assert session.in_transaction()

    gen.close()
    assert not session.in_transaction()
    engine.dispose()
