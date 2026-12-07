"""Create M2 validation outcome tables: validation_runs, record_validation_statuses (D1)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_m2_validation_outcomes"
down_revision: str | None = "0002_m2_canonical_model"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create validation_runs and record_validation_statuses tables."""
    op.create_table(
        "validation_runs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("flags_count", sa.Integer(), nullable=False),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_validation_runs_company_id"), "validation_runs", ["company_id"], unique=False
    )
    op.create_index(
        op.f("ix_validation_runs_validated_at"),
        "validation_runs",
        ["validated_at"],
        unique=False,
    )

    op.create_table(
        "record_validation_statuses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("record_type", sa.String(length=32), nullable=False),
        sa.Column("record_id", sa.String(length=160), nullable=False),
        sa.Column("is_valid", sa.Boolean(), nullable=False),
        sa.Column("flags_json", sa.JSON(), nullable=False),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["run_id"], ["validation_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("record_type", "record_id", name="uq_record_validation_type_id"),
    )
    op.create_index(
        op.f("ix_record_validation_statuses_company_id"),
        "record_validation_statuses",
        ["company_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_record_validation_statuses_run_id"),
        "record_validation_statuses",
        ["run_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop validation_runs and record_validation_statuses tables cleanly."""
    op.drop_index(
        op.f("ix_record_validation_statuses_run_id"),
        table_name="record_validation_statuses",
    )
    op.drop_index(
        op.f("ix_record_validation_statuses_company_id"),
        table_name="record_validation_statuses",
    )
    op.drop_table("record_validation_statuses")

    op.drop_index(op.f("ix_validation_runs_validated_at"), table_name="validation_runs")
    op.drop_index(op.f("ix_validation_runs_company_id"), table_name="validation_runs")
    op.drop_table("validation_runs")
