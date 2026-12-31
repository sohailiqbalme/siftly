"""M8 assistant SQLAlchemy ORM models (module-owned tables)."""

from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, event
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column

from app.core.db import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class AssistantHistoryImmutabilityError(ValueError):
    """Raised if code attempts an in-place UPDATE on an immutable history row."""


def _block_history_update(mapper: Mapper[object], connection: Connection, target: object) -> None:
    """SQLAlchemy before_update listener preventing in-place history edits (FR-12).

    Module-local: the api.py-only boundary forbids importing another
    module's guard. A corrected answer is a new row, never an edit.
    """
    del mapper, connection
    raise AssistantHistoryImmutabilityError(
        f"{type(target).__name__} is immutable and cannot be changed in place; "
        "insert a new versioned record instead."
    )


class AssistantHistoryRow(Base):
    """One saved assistant question + verified answer, owned by one user (FR-12, M8-04).

    The answer is stored as JSON (the full `VerifiedExplanation`,
    Decimals as strings); the row is append-only and never edited.
    """

    __tablename__ = "assistant_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Null for a standalone (no-company) educational ask (migration
    # 0015); a company ask always carries its company id.
    company_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), nullable=True, index=True
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    input_method: Mapped[str] = mapped_column(String(16), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False)
    answer_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )


event.listen(AssistantHistoryRow, "before_update", _block_history_update)
event.listen(AssistantHistoryRow, "before_delete", _block_history_update)

__all__ = ["AssistantHistoryImmutabilityError", "AssistantHistoryRow"]
