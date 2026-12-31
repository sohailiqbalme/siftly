"""Price-bar prior-value retention: versioned revision rows (AUD-024).

Adds `price_bar_revisions`: one immutable row per version of a price
bar. `price_bars` keeps holding the current bar per identity, but a
provider correction no longer destroys the prior values — the old
version stays here and an as-of read by retrieval time reproduces what
was known then. Existing bars are backfilled as their current version
only (earlier in-place corrections were already lost before this
migration and are not invented); a NULL `retrieved_at` stays NULL.
Postgres gets the 0013 immutability trigger; SQLite relies on the ORM
guard. Downgrade refuses to discard retained history beyond the
current bars.
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision: str = "0018_price_bar_revisions"
down_revision: str | None = "0017_assistant_conversations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create price_bar_revisions and backfill current bars as-is."""
    op.create_table(
        "price_bar_revisions",
        sa.Column("id", sa.String(255), primary_key=True),
        sa.Column(
            "price_bar_id",
            sa.String(255),
            sa.ForeignKey("price_bars.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "instrument_id",
            sa.String(36),
            sa.ForeignKey("instruments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "company_id",
            sa.String(36),
            sa.ForeignKey("companies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("open", sa.Numeric(28, 8), nullable=False),
        sa.Column("high", sa.Numeric(28, 8), nullable=False),
        sa.Column("low", sa.Numeric(28, 8), nullable=False),
        sa.Column("close", sa.Numeric(28, 8), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("adjustment", sa.String(32), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("price_bar_id", "version", name="uq_price_bar_revisions_version"),
        sa.CheckConstraint(
            "open >= 0 AND high >= 0 AND low >= 0 AND close >= 0", name="ck_pbr_ohlc_pos"
        ),
        sa.CheckConstraint("high >= low", name="ck_pbr_high_ge_low"),
        sa.CheckConstraint("volume >= 0", name="ck_pbr_volume_non_negative"),
        sa.CheckConstraint(
            "high >= open AND high >= close AND low <= open AND low <= close",
            name="ck_pbr_ohlc_envelope",
        ),
        sa.CheckConstraint(
            "adjustment IS NULL OR adjustment IN ('unadjusted', 'split_adjusted', "
            "'dividend_adjusted', 'split_and_dividend_adjusted')",
            name="ck_pbr_adjustment_basis",
        ),
        sa.CheckConstraint("version >= 1", name="ck_pbr_version_positive"),
    )
    op.create_index("ix_price_bar_revisions_price_bar_id", "price_bar_revisions", ["price_bar_id"])
    op.create_index(
        "ix_price_bar_revisions_instrument_id", "price_bar_revisions", ["instrument_id"]
    )
    op.create_index("ix_price_bar_revisions_company_id", "price_bar_revisions", ["company_id"])
    op.create_index("ix_price_bar_revisions_trade_date", "price_bar_revisions", ["trade_date"])
    op.create_index(
        "ix_price_bar_revisions_identity_asof",
        "price_bar_revisions",
        ["instrument_id", "trade_date", "provider", "retrieved_at"],
    )

    # Backfill: each existing bar becomes the revision row for its
    # current version, values copied exactly. Prior in-place values
    # destroyed before this migration are not reconstructed.
    bind = op.get_bind()
    bars = sa.table(
        "price_bars",
        sa.column("id", sa.String),
        sa.column("instrument_id", sa.String),
        sa.column("company_id", sa.String),
        sa.column("trade_date", sa.Date),
        sa.column("currency", sa.String),
        sa.column("open", sa.Numeric(28, 8)),
        sa.column("high", sa.Numeric(28, 8)),
        sa.column("low", sa.Numeric(28, 8)),
        sa.column("close", sa.Numeric(28, 8)),
        sa.column("volume", sa.BigInteger),
        sa.column("provider", sa.String),
        sa.column("adjustment", sa.String),
        sa.column("retrieved_at", sa.DateTime(timezone=True)),
        sa.column("version", sa.Integer),
    )
    revisions = sa.table(
        "price_bar_revisions",
        sa.column("id", sa.String),
        sa.column("price_bar_id", sa.String),
        sa.column("instrument_id", sa.String),
        sa.column("company_id", sa.String),
        sa.column("trade_date", sa.Date),
        sa.column("currency", sa.String),
        sa.column("open", sa.Numeric(28, 8)),
        sa.column("high", sa.Numeric(28, 8)),
        sa.column("low", sa.Numeric(28, 8)),
        sa.column("close", sa.Numeric(28, 8)),
        sa.column("volume", sa.BigInteger),
        sa.column("provider", sa.String),
        sa.column("adjustment", sa.String),
        sa.column("version", sa.Integer),
        sa.column("retrieved_at", sa.DateTime(timezone=True)),
        sa.column("recorded_at", sa.DateTime(timezone=True)),
    )
    recorded_at = datetime.now(UTC)
    rows = bind.execute(sa.select(bars)).mappings().all()
    if rows:
        bind.execute(
            revisions.insert(),
            [
                {
                    "id": f"{row['id']}:v{int(row['version'] or 1)}",
                    "price_bar_id": row["id"],
                    "instrument_id": row["instrument_id"],
                    "company_id": row["company_id"],
                    "trade_date": row["trade_date"],
                    "currency": row["currency"],
                    "open": row["open"],
                    "high": row["high"],
                    "low": row["low"],
                    "close": row["close"],
                    "volume": row["volume"],
                    "provider": row["provider"],
                    "adjustment": row["adjustment"],
                    "version": int(row["version"] or 1),
                    "retrieved_at": row["retrieved_at"],
                    "recorded_at": recorded_at,
                }
                for row in rows
            ],
        )

    if bind.dialect.name == "postgresql":
        # Function created by 0013; revisions are evidence-bearing.
        op.execute(
            sa.text(
                "DROP TRIGGER IF EXISTS trg_price_bar_revisions_immutable "
                "ON price_bar_revisions; "
                "CREATE TRIGGER trg_price_bar_revisions_immutable "
                "BEFORE UPDATE OR DELETE ON price_bar_revisions "
                "FOR EACH ROW EXECUTE FUNCTION aidss_block_immutable_mutation()"
            )
        )


def downgrade() -> None:
    """Drop revisions, refusing to discard retained prior values."""
    bind = op.get_bind()
    extra = bind.execute(
        sa.text(
            "SELECT count(*) FROM price_bar_revisions r "
            "WHERE r.version > 1 OR NOT EXISTS ("
            "  SELECT 1 FROM price_bars b WHERE b.id = r.price_bar_id "
            "  AND b.version = r.version)"
        )
    ).scalar()
    if extra:
        raise RuntimeError(
            "cannot downgrade 0018 without losing retained price-bar "
            f"prior values ({extra} revision row(s) beyond current bars)"
        )
    if bind.dialect.name == "postgresql":
        op.execute(
            sa.text(
                "DROP TRIGGER IF EXISTS trg_price_bar_revisions_immutable ON price_bar_revisions"
            )
        )
    op.drop_index("ix_price_bar_revisions_identity_asof", table_name="price_bar_revisions")
    op.drop_index("ix_price_bar_revisions_trade_date", table_name="price_bar_revisions")
    op.drop_index("ix_price_bar_revisions_company_id", table_name="price_bar_revisions")
    op.drop_index("ix_price_bar_revisions_instrument_id", table_name="price_bar_revisions")
    op.drop_index("ix_price_bar_revisions_price_bar_id", table_name="price_bar_revisions")
    op.drop_table("price_bar_revisions")
