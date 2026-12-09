"""Unit tests for M8 assistant history persistence (FR-12, FR-19.9, M8-04)."""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.assistant import AssistantHistoryEntry, VerifiedExplanation
from app.core.config import settings
from app.modules.m8_assistant import repository
from app.modules.m8_assistant.domain.history import new_history_entry
from app.modules.m8_assistant.models import (
    AssistantHistoryImmutabilityError,
    AssistantHistoryRow,
)
from tests.unit.m6_evidence.example_inputs import make_evidence

pytestmark = pytest.mark.unit

BACKEND_DIR = Path(__file__).resolve().parents[3]
USER_A = "user-test-a"
USER_B = "user-test-b"
COMPANY_ID = "comp-test"


@pytest.fixture
def history_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[sessionmaker[Session], Engine]]:
    """Provide an Alembic-migrated SQLite DB for history tests."""
    db_file = tmp_path / "m8_history.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", db_url)
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    yield testing_session, engine
    engine.dispose()


def _make_answer(*, text: str = "Test answer.") -> VerifiedExplanation:
    """Build one verified explanation over synthetic TEST evidence."""
    return VerifiedExplanation(
        answer_text=text,
        mode="llm_verified",
        claims=[],
        cited_evidence=[make_evidence(result="0.120000")],
        generated_at=datetime(2024, 10, 15, 12, 0, 0, tzinfo=UTC),
    )


def _make_entry(
    *, user_id: str = USER_A, question: str = "What is the net margin?"
) -> AssistantHistoryEntry:
    """Build one history entry for the TEST company."""
    return new_history_entry(
        user_id=user_id,
        company_id=COMPANY_ID,
        question=question,
        input_method="typed",
        language="en",
        answer=_make_answer(),
    )


def test_save_and_get_round_trip_is_decimal_exact(
    history_env: tuple[sessionmaker[Session], Engine],
) -> None:
    """A saved entry reads back with its cited evidence intact (M8-04)."""
    testing_session, _engine = history_env
    entry = _make_entry()
    with testing_session() as db:
        repository.save_entry(db, entry)
        read_back = repository.get_entry(db, USER_A, entry.id)
    assert read_back == entry
    assert read_back is not None
    assert read_back.answer.cited_evidence[0].result == "0.120000"


def test_list_returns_only_the_owners_entries_newest_first(
    history_env: tuple[sessionmaker[Session], Engine],
) -> None:
    """History lists one user's entries, newest first, never another user's (M8-04)."""
    testing_session, _engine = history_env
    first = _make_entry(question="First question?")
    second = _make_entry(question="Second question?")
    other_user = _make_entry(user_id=USER_B, question="Other user's question?")
    with testing_session() as db:
        repository.save_entry(db, first)
        repository.save_entry(db, second)
        repository.save_entry(db, other_user)
        entries = repository.list_entries(db, USER_A)
    assert [entry.id for entry in entries] == [second.id, first.id]
    assert all(entry.user_id == USER_A for entry in entries)


def test_get_entry_for_another_user_returns_none(
    history_env: tuple[sessionmaker[Session], Engine],
) -> None:
    """An entry belonging to another user is not revealed (M8-04)."""
    testing_session, _engine = history_env
    entry = _make_entry()
    with testing_session() as db:
        repository.save_entry(db, entry)
        assert repository.get_entry(db, USER_B, entry.id) is None
        assert repository.get_entry(db, USER_A, "no-such-entry") is None


def test_history_rows_are_immutable(
    history_env: tuple[sessionmaker[Session], Engine],
) -> None:
    """An in-place edit of a saved history row raises (M8-04)."""
    testing_session, _engine = history_env
    entry = _make_entry()
    with testing_session() as db:
        repository.save_entry(db, entry)
        row = db.get(AssistantHistoryRow, entry.id)
        assert row is not None
        row.question = "Edited question?"
        with pytest.raises(AssistantHistoryImmutabilityError):
            db.flush()


def test_history_listing_survives_other_modules_snapshot_writes(
    history_env: tuple[sessionmaker[Session], Engine],
) -> None:
    """History is keyed by user, not by snapshot: other modules' runs never hide it.

    The snapshot EXISTS pattern does not apply here (there is no snapshot
    to select), but the interleave is still tested: snapshot rows written
    by other modules must not affect the history listing.
    """
    testing_session, engine = history_env
    entry = _make_entry()
    with testing_session() as db:
        repository.save_entry(db, entry)
        metadata = sa.MetaData()
        snapshots = sa.Table("analysis_snapshots", metadata, autoload_with=engine)
        for snapshot_id in ("snap-m3-run", "snap-m4-run", "snap-m6-run"):
            db.execute(
                snapshots.insert().values(
                    id=snapshot_id,
                    company_id=COMPANY_ID,
                    schema_version="1.0.0",
                    contract_version="1.0.0",
                    created_at=datetime.now(UTC),
                )
            )
        db.commit()
        entries = repository.list_entries(db, USER_A)
    assert [item.id for item in entries] == [entry.id]


def test_list_pagination_with_limit_and_offset(
    history_env: tuple[sessionmaker[Session], Engine],
) -> None:
    """History listing pages with limit and offset (M8-04)."""
    testing_session, _engine = history_env
    entries = [_make_entry(question=f"Question {index}?") for index in range(3)]
    with testing_session() as db:
        for item in entries:
            repository.save_entry(db, item)
        page_one = repository.list_entries(db, USER_A, limit=2, offset=0)
        page_two = repository.list_entries(db, USER_A, limit=2, offset=2)
    assert len(page_one) == 2
    assert len(page_two) == 1
    assert {item.id for item in page_one} | {item.id for item in page_two} == {
        item.id for item in entries
    }
