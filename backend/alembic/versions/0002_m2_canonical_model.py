"""Create M2 canonical model tables: markets, exchanges, companies, instruments, statements,
price_bars, analysis_snapshots, evidence_records, metric_results, risk_findings, peer_comparisons.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_m2_canonical_model"
down_revision: str | None = "0001_m11_accounts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create canonical market, company, statement, price, snapshot, and analysis tables."""
    op.create_table(
        "markets",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("code"),
    )

    op.create_table(
        "exchanges",
        sa.Column("mic", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("market_code", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["market_code"], ["markets.code"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("mic"),
    )
    op.create_index(op.f("ix_exchanges_market_code"), "exchanges", ["market_code"], unique=False)

    op.create_table(
        "companies",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("sector", sa.String(length=120), nullable=False),
        sa.Column("market_code", sa.String(length=16), nullable=False),
        sa.Column("fiscal_year_end_month", sa.Integer(), nullable=False),
        sa.Column("external_ids", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "fiscal_year_end_month >= 1 AND fiscal_year_end_month <= 12",
            name="ck_companies_fiscal_month",
        ),
        sa.ForeignKeyConstraint(["market_code"], ["markets.code"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_companies_market_code"), "companies", ["market_code"], unique=False)
    op.create_index(op.f("ix_companies_name"), "companies", ["name"], unique=False)
    op.create_index(op.f("ix_companies_sector"), "companies", ["sector"], unique=False)

    op.create_table(
        "instruments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("ticker", sa.String(length=32), nullable=False),
        sa.Column("exchange_mic", sa.String(length=16), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["exchange_mic"], ["exchanges.mic"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticker", "exchange_mic", name="uq_instruments_ticker_exchange"),
    )
    op.create_index(op.f("ix_instruments_company_id"), "instruments", ["company_id"], unique=False)
    op.create_index(
        op.f("ix_instruments_exchange_mic"), "instruments", ["exchange_mic"], unique=False
    )
    op.create_index(op.f("ix_instruments_ticker"), "instruments", ["ticker"], unique=False)

    op.create_table(
        "financial_statements",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("filing_type", sa.String(length=16), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("period_type", sa.String(length=16), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("filing_reference", sa.String(length=255), nullable=False),
        sa.Column("filed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("items", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "company_id",
            "filing_type",
            "period_end",
            "provider",
            name="uq_statements_company_filing_period_provider",
        ),
    )
    op.create_index(
        op.f("ix_financial_statements_company_id"),
        "financial_statements",
        ["company_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_statements_period_end"),
        "financial_statements",
        ["period_end"],
        unique=False,
    )

    op.create_table(
        "price_bars",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("instrument_id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("open", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("high", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("low", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("close", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("high >= low", name="ck_high_ge_low"),
        sa.CheckConstraint(
            "open >= 0 AND high >= 0 AND low >= 0 AND close >= 0", name="ck_ohlc_pos"
        ),
        sa.CheckConstraint("volume >= 0", name="ck_volume_non_negative"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "instrument_id",
            "trade_date",
            "provider",
            name="uq_price_bars_instrument_date_provider",
        ),
    )
    op.create_index(op.f("ix_price_bars_company_id"), "price_bars", ["company_id"], unique=False)
    op.create_index(
        op.f("ix_price_bars_instrument_id"), "price_bars", ["instrument_id"], unique=False
    )
    op.create_index(op.f("ix_price_bars_trade_date"), "price_bars", ["trade_date"], unique=False)

    op.create_table(
        "analysis_snapshots",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("contract_version", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_analysis_snapshots_company_id"),
        "analysis_snapshots",
        ["company_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_analysis_snapshots_created_by_user_id"),
        "analysis_snapshots",
        ["created_by_user_id"],
        unique=False,
    )

    op.create_table(
        "evidence_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("snapshot_id", sa.String(length=36), nullable=True),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("filing_or_field", sa.String(length=255), nullable=False),
        sa.Column("formula", sa.Text(), nullable=False),
        sa.Column("inputs", sa.JSON(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("result", sa.Text(), nullable=False),
        sa.Column("output_label", sa.String(length=32), nullable=False),
        sa.Column("contract_version", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["snapshot_id"], ["analysis_snapshots.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_evidence_records_snapshot_id"),
        "evidence_records",
        ["snapshot_id"],
        unique=False,
    )

    op.create_table(
        "metric_results",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("snapshot_id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_id", sa.String(length=36), nullable=False),
        sa.Column("metric_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(status = 'computed' AND value IS NOT NULL) OR "
            "(status IN ('not_applicable', 'insufficient_data') AND value IS NULL)",
            name="ck_metric_status_value_consistency",
        ),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_records.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["analysis_snapshots.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "snapshot_id",
            "metric_id",
            "period_end",
            "version",
            name="uq_metric_results_snapshot_metric_period_version",
        ),
    )
    op.create_index(
        op.f("ix_metric_results_company_id"), "metric_results", ["company_id"], unique=False
    )
    op.create_index(
        op.f("ix_metric_results_evidence_id"), "metric_results", ["evidence_id"], unique=False
    )
    op.create_index(
        op.f("ix_metric_results_metric_id"), "metric_results", ["metric_id"], unique=False
    )
    op.create_index(
        op.f("ix_metric_results_period_end"), "metric_results", ["period_end"], unique=False
    )
    op.create_index(
        op.f("ix_metric_results_snapshot_id"), "metric_results", ["snapshot_id"], unique=False
    )

    op.create_table(
        "risk_findings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("snapshot_id", sa.String(length=36), nullable=False),
        sa.Column("company_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_id", sa.String(length=36), nullable=False),
        sa.Column("rule_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("label", sa.String(length=32), nullable=False),
        sa.Column("triggered", sa.Boolean(), nullable=False),
        sa.Column("threshold_version", sa.String(length=64), nullable=False),
        sa.Column("affected_periods", sa.JSON(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_records.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["analysis_snapshots.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_risk_findings_company_id"), "risk_findings", ["company_id"], unique=False
    )
    op.create_index(
        op.f("ix_risk_findings_evidence_id"), "risk_findings", ["evidence_id"], unique=False
    )
    op.create_index(op.f("ix_risk_findings_rule_id"), "risk_findings", ["rule_id"], unique=False)
    op.create_index(
        op.f("ix_risk_findings_snapshot_id"), "risk_findings", ["snapshot_id"], unique=False
    )

    op.create_table(
        "peer_comparisons",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("snapshot_id", sa.String(length=36), nullable=False),
        sa.Column("target_company_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_id", sa.String(length=36), nullable=False),
        sa.Column("metric_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("target_position", sa.String(length=32), nullable=False),
        sa.Column("peer_median", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("peer_min", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("peer_max", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("fiscal_year_mismatch_flagged", sa.Boolean(), nullable=False),
        sa.Column("peer_company_ids", sa.JSON(), nullable=False),
        sa.Column("peer_values", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_records.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["snapshot_id"], ["analysis_snapshots.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_peer_comparisons_evidence_id"),
        "peer_comparisons",
        ["evidence_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_peer_comparisons_metric_id"), "peer_comparisons", ["metric_id"], unique=False
    )
    op.create_index(
        op.f("ix_peer_comparisons_snapshot_id"),
        "peer_comparisons",
        ["snapshot_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_peer_comparisons_target_company_id"),
        "peer_comparisons",
        ["target_company_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop Step 1 canonical tables in reverse dependency order, preserving 0001_m11_accounts."""
    op.drop_index(op.f("ix_peer_comparisons_target_company_id"), table_name="peer_comparisons")
    op.drop_index(op.f("ix_peer_comparisons_snapshot_id"), table_name="peer_comparisons")
    op.drop_index(op.f("ix_peer_comparisons_metric_id"), table_name="peer_comparisons")
    op.drop_index(op.f("ix_peer_comparisons_evidence_id"), table_name="peer_comparisons")
    op.drop_table("peer_comparisons")

    op.drop_index(op.f("ix_risk_findings_snapshot_id"), table_name="risk_findings")
    op.drop_index(op.f("ix_risk_findings_rule_id"), table_name="risk_findings")
    op.drop_index(op.f("ix_risk_findings_evidence_id"), table_name="risk_findings")
    op.drop_index(op.f("ix_risk_findings_company_id"), table_name="risk_findings")
    op.drop_table("risk_findings")

    op.drop_index(op.f("ix_metric_results_snapshot_id"), table_name="metric_results")
    op.drop_index(op.f("ix_metric_results_period_end"), table_name="metric_results")
    op.drop_index(op.f("ix_metric_results_metric_id"), table_name="metric_results")
    op.drop_index(op.f("ix_metric_results_evidence_id"), table_name="metric_results")
    op.drop_index(op.f("ix_metric_results_company_id"), table_name="metric_results")
    op.drop_table("metric_results")

    op.drop_index(op.f("ix_evidence_records_snapshot_id"), table_name="evidence_records")
    op.drop_table("evidence_records")

    op.drop_index(op.f("ix_analysis_snapshots_created_by_user_id"), table_name="analysis_snapshots")
    op.drop_index(op.f("ix_analysis_snapshots_company_id"), table_name="analysis_snapshots")
    op.drop_table("analysis_snapshots")

    op.drop_index(op.f("ix_price_bars_trade_date"), table_name="price_bars")
    op.drop_index(op.f("ix_price_bars_instrument_id"), table_name="price_bars")
    op.drop_index(op.f("ix_price_bars_company_id"), table_name="price_bars")
    op.drop_table("price_bars")

    op.drop_index(op.f("ix_financial_statements_period_end"), table_name="financial_statements")
    op.drop_index(op.f("ix_financial_statements_company_id"), table_name="financial_statements")
    op.drop_table("financial_statements")

    op.drop_index(op.f("ix_instruments_ticker"), table_name="instruments")
    op.drop_index(op.f("ix_instruments_exchange_mic"), table_name="instruments")
    op.drop_index(op.f("ix_instruments_company_id"), table_name="instruments")
    op.drop_table("instruments")

    op.drop_index(op.f("ix_companies_sector"), table_name="companies")
    op.drop_index(op.f("ix_companies_name"), table_name="companies")
    op.drop_index(op.f("ix_companies_market_code"), table_name="companies")
    op.drop_table("companies")

    op.drop_index(op.f("ix_exchanges_market_code"), table_name="exchanges")
    op.drop_table("exchanges")

    op.drop_table("markets")
