"""Persist metric reporting type without guessing ambiguous legacy rows (AUD-008)."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012_metric_period_type"
down_revision: str | None = "0011_evidence_capacity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Backfill only when every matching statement agrees on period type."""
    with op.batch_alter_table("metric_results") as batch:
        batch.add_column(sa.Column("period_type", sa.String(16), nullable=True))
        batch.drop_constraint("uq_metric_results_snapshot_metric_period_version", type_="unique")
        batch.create_unique_constraint(
            "uq_metric_results_snapshot_metric_period_type_version",
            ["snapshot_id", "metric_id", "period_end", "period_type", "version"],
        )
        batch.create_check_constraint(
            "ck_metric_period_type", "period_type IS NULL OR period_type IN ('annual', 'quarterly')"
        )
    op.execute(
        sa.text(
            "UPDATE metric_results SET period_type = ("
            "SELECT min(s.period_type) FROM financial_statements AS s "
            "WHERE s.company_id = metric_results.company_id "
            "AND s.period_end = metric_results.period_end "
            "HAVING count(DISTINCT s.period_type) = 1)"
        )
    )
    op.create_index(
        "ix_metric_company_metric_type_end",
        "metric_results",
        ["company_id", "metric_id", "period_type", "period_end"],
    )


def downgrade() -> None:
    """Refuse to merge annual and quarterly rows sharing an old unique key."""
    bind = op.get_bind()
    collision = bind.execute(
        sa.text(
            "SELECT 1 FROM metric_results GROUP BY snapshot_id, metric_id, period_end, version "
            "HAVING count(*) > 1 LIMIT 1"
        )
    ).first()
    if collision:
        raise RuntimeError("cannot remove metric period_type: old unique key would collide")
    op.drop_index("ix_metric_company_metric_type_end", table_name="metric_results")
    with op.batch_alter_table("metric_results") as batch:
        batch.drop_constraint("ck_metric_period_type", type_="check")
        batch.drop_constraint("uq_metric_results_snapshot_metric_period_type_version", type_="unique")
        batch.create_unique_constraint(
            "uq_metric_results_snapshot_metric_period_version",
            ["snapshot_id", "metric_id", "period_end", "version"],
        )
        batch.drop_column("period_type")
