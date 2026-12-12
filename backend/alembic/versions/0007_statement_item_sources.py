"""Add item_sources provenance to financial_statements.

Each canonical line item records the exact XBRL concept it was reported
under (e.g. ``us-gaap:GrossProfit`` or an alternate same-line tag), so an
alternate tag is disclosed in the metric Evidence instead of hidden.
Existing rows keep NULL (provenance honestly unknown).
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0007_statement_item_sources"
down_revision: str | None = "0006_price_bar_provenance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the nullable item_sources JSON column."""
    op.add_column("financial_statements", sa.Column("item_sources", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Drop the item_sources column."""
    op.drop_column("financial_statements", "item_sources")
