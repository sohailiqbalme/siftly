"""Add OBS-001 filing-event evidence tables (night run T5).

One immutable check row per SEC submissions feed read
(`filing_event_checks`: status, checked date range, checked-at, source,
observation version) plus its dated event rows (`filing_events`: kind,
form, 8-K item, filing/report dates, accession number, filing link).
Observation only — no score, no advice. Supervisor approval pending
(TODO(supervisor), D102).
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0008_filing_event_evidence"
down_revision: str | None = "0007_statement_item_sources"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create filing_event_checks and filing_events."""
    op.create_table(
        "filing_event_checks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "company_id",
            sa.String(36),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("observation_id", sa.String(32), nullable=False),
        sa.Column("observation_version", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("checked_from", sa.Date(), nullable=True),
        sa.Column("checked_to", sa.Date(), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_filing_event_checks_company_id", "filing_event_checks", ["company_id"]
    )
    op.create_index("ix_filing_event_checks_created_at", "filing_event_checks", ["created_at"])
    op.create_table(
        "filing_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "check_id",
            sa.String(36),
            sa.ForeignKey("filing_event_checks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "company_id",
            sa.String(36),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(48), nullable=False),
        sa.Column("form", sa.String(32), nullable=False),
        sa.Column("item", sa.String(16), nullable=True),
        sa.Column("filing_date", sa.Date(), nullable=False),
        sa.Column("report_date", sa.Date(), nullable=True),
        sa.Column("accession_number", sa.String(32), nullable=False),
        sa.Column("filing_url", sa.Text(), nullable=False),
        sa.Column("source", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "check_id", "accession_number", "kind", name="uq_filing_events_check_event"
        ),
    )
    op.create_index("ix_filing_events_check_id", "filing_events", ["check_id"])
    op.create_index("ix_filing_events_company_id", "filing_events", ["company_id"])
    op.create_index("ix_filing_events_filing_date", "filing_events", ["filing_date"])


def downgrade() -> None:
    """Drop filing_events and filing_event_checks."""
    op.drop_index("ix_filing_events_filing_date", table_name="filing_events")
    op.drop_index("ix_filing_events_company_id", table_name="filing_events")
    op.drop_index("ix_filing_events_check_id", table_name="filing_events")
    op.drop_table("filing_events")
    op.drop_index("ix_filing_event_checks_created_at", table_name="filing_event_checks")
    op.drop_index("ix_filing_event_checks_company_id", table_name="filing_event_checks")
    op.drop_table("filing_event_checks")
