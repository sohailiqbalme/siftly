"""Persisted assistant conversations (Phase 09 round 2, P09-011..017).

Adds `assistant_conversations`: one owner-scoped row per thread holding
only carried context (company, peers, period, topic, language kind,
expertise) so switch/clear/compare/follow-up/correction/topic turns
survive across requests. No claim text is stored. `assistant_history`
gains a nullable `conversation_id` FK (SET NULL on thread delete);
existing rows keep a null conversation — no thread is invented for
them. Downgrade drops the column and table; history answers are
untouched either way.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0017_assistant_conversations"
down_revision: str | None = "0016_rm08_provenance_integrity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create assistant_conversations and link history rows to threads."""
    op.create_table(
        "assistant_conversations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "company_id",
            sa.String(36),
            sa.ForeignKey("companies.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("company_label", sa.String(200), nullable=True),
        sa.Column("peer_company_ids", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("period_year", sa.Integer(), nullable=True),
        sa.Column("topic", sa.String(64), nullable=True),
        sa.Column("language_kind", sa.String(16), nullable=False, server_default="en"),
        sa.Column("expertise", sa.String(16), nullable=False, server_default="general"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_assistant_conversations_user_id", "assistant_conversations", ["user_id"])
    op.create_index(
        "ix_assistant_conversations_company_id", "assistant_conversations", ["company_id"]
    )
    with op.batch_alter_table("assistant_history") as batch_op:
        batch_op.add_column(
            sa.Column(
                "conversation_id",
                sa.String(36),
                sa.ForeignKey(
                    "assistant_conversations.id",
                    ondelete="SET NULL",
                    name="fk_assistant_history_conversation_id",
                ),
                nullable=True,
            )
        )
        batch_op.create_index("ix_assistant_history_conversation_id", ["conversation_id"])


def downgrade() -> None:
    """Drop the history link and the conversations table."""
    with op.batch_alter_table("assistant_history") as batch_op:
        batch_op.drop_index("ix_assistant_history_conversation_id")
        batch_op.drop_column("conversation_id")
    op.drop_index("ix_assistant_conversations_company_id", table_name="assistant_conversations")
    op.drop_index("ix_assistant_conversations_user_id", table_name="assistant_conversations")
    op.drop_table("assistant_conversations")
