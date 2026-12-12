"""Add T10A threshold-distance JSON to risk_findings (night run T10).

One nullable JSON column holding the per-leg distance entries computed
when the finding was produced. Rows stored before this migration keep
NULL and read back with no distances — a distance is never back-filled
or guessed for an old finding.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0009_threshold_distances"
down_revision: str | None = "0008_filing_event_evidence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the threshold_distances JSON column to risk_findings."""
    op.add_column("risk_findings", sa.Column("threshold_distances", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Drop the threshold_distances column."""
    op.drop_column("risk_findings", "threshold_distances")
