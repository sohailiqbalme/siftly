"""Immutability guard for saved M2/M6 analysis snapshots, metric results, and evidence."""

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
