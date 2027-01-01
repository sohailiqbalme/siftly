"""Assistant conversation focal concepts (evidence/peer fixes).

Adds `assistant_conversations.focal_concepts`: the canonical concept
ids a thread is about (for example the two ratios being compared), so
follow-ups ("which book and page support that formula?", "explain it
in Urdu") resolve the prior metric instead of guessing from an intent
label. Only concept ids are stored — never claim text or figures.
Existing rows default to an empty list; no topic is invented for them.
Downgrade drops the column; history answers are untouched.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0019_assistant_focal_concepts"
down_revision: str | None = "0018_price_bar_revisions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the focal-concepts column with an empty-list default."""
    with op.batch_alter_table("assistant_conversations") as batch_op:
        batch_op.add_column(
            sa.Column("focal_concepts", sa.JSON(), nullable=False, server_default="[]")
        )


def downgrade() -> None:
    """Drop the focal-concepts column."""
    with op.batch_alter_table("assistant_conversations") as batch_op:
        batch_op.drop_column("focal_concepts")
