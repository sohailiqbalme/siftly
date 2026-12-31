"""Standalone assistant asks: history rows may have no company.

`assistant_history.company_id` becomes nullable so a no-company
educational ask (POST /api/v1/assistant/ask without a company) is
saved to the asker's history exactly like a company ask (FR-19),
with a null company instead of a placeholder. Existing rows keep
their company id. Downgrade refuses while any standalone row exists,
because restoring NOT NULL would have to invent a company for it.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015_assistant_history_optional_company"
down_revision: str | None = "0014_rm06_item_durations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Allow null company_id on assistant_history."""
    with op.batch_alter_table("assistant_history") as batch_op:
        batch_op.alter_column(
            "company_id",
            existing_type=sa.String(36),
            nullable=True,
        )


def downgrade() -> None:
    """Restore NOT NULL, refusing to invent a company for standalone rows."""
    bind = op.get_bind()
    count = bind.execute(
        sa.text("SELECT COUNT(*) FROM assistant_history WHERE company_id IS NULL")
    ).scalar_one()
    if count:
        raise RuntimeError(
            f"refusing downgrade: {count} standalone assistant history row(s) "
            "have no company and would need an invented one"
        )
    with op.batch_alter_table("assistant_history") as batch_op:
        batch_op.alter_column(
            "company_id",
            existing_type=sa.String(36),
            nullable=False,
        )
