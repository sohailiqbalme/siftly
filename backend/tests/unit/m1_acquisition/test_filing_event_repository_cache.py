# m1_acquisition — AUD-048f cached sa.inspect in filing_event_repository.
"""Positive result cached per session; negative never cached."""

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.modules.m1_acquisition import filing_event_repository as repo

pytestmark = pytest.mark.unit


def _create_tables(engine: sa.engine.Engine) -> None:
    metadata = sa.MetaData()
    sa.Table("filing_event_checks", metadata, sa.Column("id", sa.String))
    sa.Table("filing_events", metadata, sa.Column("id", sa.String))
    metadata.create_all(engine)


def test_inspect_cached_after_tables_exist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AUD-048f: repeat calls in one session inspect once; a new
    session re-inspects, so a downgrade under the process is seen."""
    engine = sa.create_engine("sqlite://")
    _create_tables(engine)
    calls = 0
    real_inspect = sa.inspect

    def counting_inspect(bind: object) -> object:
        nonlocal calls
        calls += 1
        return real_inspect(bind)

    monkeypatch.setattr(sa, "inspect", counting_inspect)
    with Session(engine) as db:
        assert repo.filing_event_tables_exist(db) is True
        assert repo.filing_event_tables_exist(db) is True
    assert calls == 1
    with Session(engine) as db:
        assert repo.filing_event_tables_exist(db) is True
    assert calls == 2


def test_negative_result_not_cached_migration_seen() -> None:
    """AUD-048f/AUD-040: tables created later are seen on the next call."""
    engine = sa.create_engine("sqlite://")
    with Session(engine) as db:
        assert repo.filing_event_tables_exist(db) is False
        _create_tables(engine)
        assert repo.filing_event_tables_exist(db) is True
        assert repo.filing_event_tables_exist(db) is True
