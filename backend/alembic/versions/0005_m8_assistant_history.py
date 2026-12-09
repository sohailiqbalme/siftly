"""Create the M8 assistant_history table: one immutable row per ask (FR-12, FR-19.9)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0005_m8_assistant_history"
down_revision: str | None = "0004_m6_reports"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the assistant_history table (one row per saved question + answer)."""
    op.create_table(
        "assistant_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("input_method", sa.String(length=16), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("answer_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_assistant_history_user_id"), "assistant_history", ["user_id"], unique=False
    )
    op.create_index(
        op.f("ix_assistant_history_company_id"),
        "assistant_history",
        ["company_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assistant_history_created_at"),
        "assistant_history",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    """Drop the assistant_history table cleanly."""
    op.drop_index(op.f("ix_assistant_history_created_at"), table_name="assistant_history")
    op.drop_index(op.f("ix_assistant_history_company_id"), table_name="assistant_history")
    op.drop_index(op.f("ix_assistant_history_user_id"), table_name="assistant_history")
    op.drop_table("assistant_history")
