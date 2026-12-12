"""Add price-bar provenance columns: adjustment, retrieved_at, version.

Provider corrections now upsert in place (audit finding 6/8): the
adjustment basis the provider was asked for, when the bar was last
retrieved, and a correction version counter are stored on the row.
Existing rows keep NULL adjustment/retrieved_at (honestly unknown) and
version 1.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006_price_bar_provenance"
down_revision: str | None = "0005_m8_assistant_history"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add adjustment / retrieved_at / version to price_bars."""
    op.add_column("price_bars", sa.Column("adjustment", sa.String(length=32), nullable=True))
    op.add_column(
        "price_bars", sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "price_bars",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    """Drop the provenance columns."""
    op.drop_column("price_bars", "version")
    op.drop_column("price_bars", "retrieved_at")
    op.drop_column("price_bars", "adjustment")
