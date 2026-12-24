"""Immutability guards for saved snapshots, metrics, evidence and statements."""

from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapper


class ImmutabilityError(ValueError):
    """Raised if code attempts an in-place UPDATE on an immutable canonical record."""


def block_immutable_update(
    mapper: Mapper[object],
    connection: Connection,
    target: object,
) -> None:
    """SQLAlchemy before_update listener preventing in-place updates (FR-9)."""
    del mapper, connection
    raise ImmutabilityError(
        f"{type(target).__name__} is immutable and cannot be updated in place; "
        "insert a new versioned record instead."
    )


def block_immutable_delete(
    mapper: Mapper[object],
    connection: Connection,
    target: object,
) -> None:
    """SQLAlchemy before_delete listener (AUD-024): rows are append-only.

    Legitimate deletion (account deletion, legacy pruning) goes through
    Core deletes inside a transaction that first calls
    ``app.core.db.allow_immutable_mutation`` — never ORM entity deletes.
    """
    del mapper, connection
    raise ImmutabilityError(
        f"{type(target).__name__} is immutable and cannot be deleted; "
        "history is retained, a correction is a new versioned record."
    )
