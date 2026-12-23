"""Align persisted Evidence text capacities with the validated contract (AUD-012)."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011_evidence_capacity"
down_revision: str | None = "0010_m11_api_keys"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Widen provenance columns without changing any stored evidence."""
    with op.batch_alter_table("evidence_records") as batch:
        batch.alter_column("source", existing_type=sa.String(120), type_=sa.String(1000))
        batch.alter_column("filing_or_field", existing_type=sa.String(255), type_=sa.String(1000))
        batch.alter_column("version", existing_type=sa.String(64), type_=sa.String(256))


def downgrade() -> None:
    """Refuse a narrowing downgrade when it would lose valid evidence."""
    bind = op.get_bind()
    maximums = bind.execute(
        sa.text(
            "SELECT max(length(source)), max(length(filing_or_field)), "
            "max(length(version)) FROM evidence_records"
        )
    ).one()
    if any((size or 0) > limit for size, limit in zip(maximums, (120, 255, 64), strict=True)):
        raise RuntimeError("cannot narrow evidence columns while oversized records exist")
    with op.batch_alter_table("evidence_records") as batch:
        batch.alter_column("source", existing_type=sa.String(1000), type_=sa.String(120))
        batch.alter_column("filing_or_field", existing_type=sa.String(1000), type_=sa.String(255))
        batch.alter_column("version", existing_type=sa.String(256), type_=sa.String(64))
