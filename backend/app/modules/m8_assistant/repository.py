"""M8 assistant database repository (ORM/parameterized queries only)."""

import json
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.contracts.assistant import AssistantHistoryEntry, VerifiedExplanation
from app.core.db import allow_immutable_mutation
from app.modules.m8_assistant.models import (
    AssistantConversationRow,
    AssistantHistoryRow,
)


def _ensure_utc(value: datetime) -> datetime:
    """Attach UTC to a naive stored timestamp (SQLite stores no zone)."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _answer_to_json(answer: VerifiedExplanation) -> dict[str, object]:
    """Serialise an answer to a plain JSON-safe dict, Decimals as strings.

    `StrictDecimal` rejects floats, so `model_dump(mode="json")` cannot
    round-trip: Decimals become floats and fail validation on read-back.
    Strings parse back to the exact same Decimal in JSON mode.
    """
    dumped = answer.model_dump(mode="python")
    return json.loads(json.dumps(dumped, default=str))  # type: ignore[no-any-return]


def _answer_from_json(data: dict[str, object]) -> VerifiedExplanation:
    """Rebuild an answer from its stored JSON, Decimal-exact."""
    return VerifiedExplanation.model_validate_json(json.dumps(data))


def _row_to_entry(row: AssistantHistoryRow) -> AssistantHistoryEntry:
    """Rebuild a history entry from its stored row."""
    return AssistantHistoryEntry(
        id=row.id,
        user_id=row.user_id,
        company_id=row.company_id,
        conversation_id=row.conversation_id,
        question=row.question,
        input_method=row.input_method,  # type: ignore[arg-type]
        language=row.language,  # type: ignore[arg-type]
        answer=_answer_from_json(row.answer_json),
        created_at=_ensure_utc(row.created_at),
    )


def save_entry(db: Session, entry: AssistantHistoryEntry) -> AssistantHistoryEntry:
    """Persist one history entry (insert only, never an edit)."""
    row = AssistantHistoryRow(
        id=entry.id,
        user_id=entry.user_id,
        company_id=entry.company_id,
        conversation_id=entry.conversation_id,
        question=entry.question,
        input_method=entry.input_method,
        language=entry.language,
        answer_json=_answer_to_json(entry.answer),
        created_at=entry.created_at,
    )
    db.add(row)
    db.commit()
    return entry


def list_entries(
    db: Session, user_id: str, *, limit: int = 20, offset: int = 0
) -> list[AssistantHistoryEntry]:
    """Return one user's entries, newest first. Never another user's."""
    stmt = (
        select(AssistantHistoryRow)
        .where(AssistantHistoryRow.user_id == user_id)
        .order_by(AssistantHistoryRow.created_at.desc(), AssistantHistoryRow.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [_row_to_entry(row) for row in db.scalars(stmt).all()]


def get_entry(db: Session, user_id: str, entry_id: str) -> AssistantHistoryEntry | None:
    """Return one entry by id, only when it belongs to `user_id`."""
    stmt = select(AssistantHistoryRow).where(
        AssistantHistoryRow.id == entry_id,
        AssistantHistoryRow.user_id == user_id,
    )
    row = db.scalars(stmt).first()
    if row is None:
        return None
    return _row_to_entry(row)


def save_conversation(db: Session, row: AssistantConversationRow) -> AssistantConversationRow:
    """Insert or update one conversation row (its context is mutable)."""
    existing = db.get(AssistantConversationRow, row.id)
    if existing is None:
        db.add(row)
        db.commit()
        return row
    existing.company_id = row.company_id
    existing.company_label = row.company_label
    existing.peer_company_ids = list(row.peer_company_ids)
    existing.period_year = row.period_year
    existing.topic = row.topic
    existing.language_kind = row.language_kind
    existing.expertise = row.expertise
    existing.updated_at = datetime.now(UTC)
    db.commit()
    return existing


def get_conversation(
    db: Session, user_id: str, conversation_id: str
) -> AssistantConversationRow | None:
    """One conversation, only when it belongs to `user_id` (P09-017)."""
    stmt = select(AssistantConversationRow).where(
        AssistantConversationRow.id == conversation_id,
        AssistantConversationRow.user_id == user_id,
    )
    return db.scalars(stmt).first()


def list_all_entries(db: Session, user_id: str) -> list[AssistantHistoryEntry]:
    """Every entry the owner has, for retention/export decisions."""
    stmt = (
        select(AssistantHistoryRow)
        .where(AssistantHistoryRow.user_id == user_id)
        .order_by(AssistantHistoryRow.created_at.desc(), AssistantHistoryRow.id.desc())
    )
    return [_row_to_entry(row) for row in db.scalars(stmt).all()]


def delete_entries(db: Session, user_id: str, entry_ids: list[str]) -> int:
    """Delete the owner's own history rows by id; returns rows deleted.

    Owner-scoped in the WHERE clause, so another user's ids delete
    nothing. Bulk delete (not ORM entity delete) with the
    transaction-scoped immutability bypass: history is append-only
    against edits, but the owner may delete their own history under
    the retention/deletion policy (P09-027).
    """
    if not entry_ids:
        return 0
    allow_immutable_mutation(db)
    result = db.execute(
        delete(AssistantHistoryRow).where(
            AssistantHistoryRow.user_id == user_id,
            AssistantHistoryRow.id.in_(entry_ids),
        )
    )
    db.commit()
    return int(result.rowcount or 0)  # type: ignore[attr-defined]
