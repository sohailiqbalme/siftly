"""RM-08 frozen-provenance integrity columns on reports.

Adds ``integrity_hash`` (nullable) and ``provenance_state`` to the
``reports`` snapshot table. Existing rows are backfilled explicitly:
``provenance_state='unknown'`` with a NULL hash — their provenance was
never frozen and must not be invented from live rows (AUD-023).
New snapshots write the hash/state mirrored from the frozen
provenance inside ``report_json``. Downgrade drops both columns; the
frozen provenance inside ``report_json`` is untouched either way.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0016_rm08_provenance_integrity"
down_revision: str | None = "0015_assistant_history_optional_company"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add integrity columns; legacy rows stay explicit unknown."""
    with op.batch_alter_table("reports") as batch_op:
        batch_op.add_column(sa.Column("integrity_hash", sa.String(64), nullable=True))
        batch_op.add_column(
            sa.Column(
                "provenance_state",
                sa.String(16),
                nullable=False,
                server_default="unknown",
            )
        )


def downgrade() -> None:
    """Drop the integrity columns (report_json provenance is retained)."""
    with op.batch_alter_table("reports") as batch_op:
        batch_op.drop_column("provenance_state")
        batch_op.drop_column("integrity_hash")
