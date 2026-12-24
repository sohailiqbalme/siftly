"""RM-06 per-item statement durations (AUD-007).

``financial_statements.item_durations`` stores, per canonical line item,
the span the reported value covers (annual / quarterly standalone /
year-to-date cumulative / point-in-time / unknown) as JSON. Existing
rows keep NULL: a legacy duration is honestly unknown, never backfilled
by guessing that a stored 10-Q cash flow was a standalone quarter.
Downgrade drops the column (the metadata is reproducible only by
re-ingestion, so it refuses when any row carries durations).
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_rm06_item_durations"
down_revision: str | None = "0013_rm04_integrity_versioning"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the nullable per-item duration JSON column."""
    op.add_column(
        "financial_statements",
        sa.Column("item_durations", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    """Drop the column, refusing to destroy recorded duration metadata."""
    bind = op.get_bind()
    count = bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM financial_statements "
            "WHERE item_durations IS NOT NULL"
        )
    ).scalar_one()
    if count:
        raise RuntimeError(
            f"refusing downgrade: {count} statement(s) carry item_durations "
            "metadata that would be destroyed"
        )
    op.drop_column("financial_statements", "item_durations")
