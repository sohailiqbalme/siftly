"""Assistant history retention, deletion and export policy (P09-027).

One job: decide, purely, which history entries a retention policy
keeps, which an owner may delete, and what an owner export contains.
History rows themselves are immutable and owner-scoped in the
repository; this policy never widens access — export and deletion
only ever name the owner's own entries, and an export carries the
question, answer text, language and timestamps, never another user's
data, secrets or raw provider payloads. The retention length is a
policy input, not an invented product promise: callers pass the
configured value and the default is labelled provisional.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.contracts.assistant import AssistantHistoryEntry

# Provisional until the team/supervisor confirms a retention period;
# named as such everywhere it surfaces, never presented as settled.
PROVISIONAL_RETENTION_DAYS = 365


@dataclass(frozen=True)
class RetentionDecision:
    """Entries to keep and entries past the retention window."""

    keep: tuple[AssistantHistoryEntry, ...]
    expired: tuple[AssistantHistoryEntry, ...]
    retention_days: int
    provisional: bool = True


def retention_decision(
    entries: list[AssistantHistoryEntry],
    *,
    owner_id: str,
    now: datetime,
    retention_days: int = PROVISIONAL_RETENTION_DAYS,
) -> RetentionDecision:
    """Split the owner's entries into keep/expired at `now`.

    Another owner's entries in the input are ignored entirely: the
    policy cannot expire, keep or even count them.
    """
    if retention_days < 1:
        raise ValueError("retention_days must be positive")
    cutoff = now - timedelta(days=retention_days)
    own = [entry for entry in entries if entry.user_id == owner_id]
    keep = tuple(entry for entry in own if entry.created_at >= cutoff)
    expired = tuple(entry for entry in own if entry.created_at < cutoff)
    return RetentionDecision(keep, expired, retention_days)


def deletable_entry_ids(
    entries: list[AssistantHistoryEntry],
    *,
    owner_id: str,
    requested_ids: list[str],
) -> tuple[str, ...]:
    """Requested ids the owner may delete: only their own entries."""
    own_ids = {entry.id for entry in entries if entry.user_id == owner_id}
    return tuple(entry_id for entry_id in requested_ids if entry_id in own_ids)


def export_history(
    entries: list[AssistantHistoryEntry], *, owner_id: str
) -> list[dict[str, object]]:
    """The owner's export: question, verified answer, language, time.

    Minimised by construction — no user id, no internal row fields,
    no evidence inputs beyond the cited source names.
    """
    exported: list[dict[str, object]] = []
    for entry in entries:
        if entry.user_id != owner_id:
            continue
        exported.append(
            {
                "question": entry.question,
                "answer_text": entry.answer.answer_text,
                "language": entry.language,
                "company_id": entry.company_id,
                "created_at": entry.created_at.isoformat(),
                "cited_sources": [record.source for record in entry.answer.cited_evidence],
            }
        )
    return exported
