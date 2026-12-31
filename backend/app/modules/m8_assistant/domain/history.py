"""M8 assistant history entry assembly (FR-12, M8-04).

One job: build the `AssistantHistoryEntry` contract for a finished
ask. Persistence lives in `repository.py`.
"""

from datetime import UTC, datetime
from uuid import uuid4

from app.contracts.assistant import (
    AssistantHistoryEntry,
    AssistantLanguage,
    InputMethod,
    VerifiedExplanation,
)


def new_history_entry(
    *,
    user_id: str,
    company_id: str | None,
    question: str,
    input_method: InputMethod,
    language: AssistantLanguage,
    answer: VerifiedExplanation,
    conversation_id: str | None = None,
) -> AssistantHistoryEntry:
    """Build one history entry with a fresh id and timestamp."""
    return AssistantHistoryEntry(
        id=str(uuid4()),
        user_id=user_id,
        company_id=company_id,
        conversation_id=conversation_id,
        question=question,
        input_method=input_method,
        language=language,
        answer=answer,
        created_at=datetime.now(UTC),
    )
