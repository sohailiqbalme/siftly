"""RM-04 database integrity: versioned statements, constraints, precision,
and Postgres immutability triggers (AUD-008/012/024/025/040).

Design notes (see docs/03-design/database.md for the full record):

- Statements gain a restatement lineage: ``filing_family`` (10-K/A belongs
  to the 10-K family), ``version`` and ``supersedes_id``. Uniqueness moves
  from (company, filing_type, period_end, provider) — which forced
  restatements to overwrite — to the lineage key
  (company, filing_family, period_type, period_end, provider, version),
  so an original, its restatement and its amendment coexist as versions
  and valid annual/quarterly durations never block each other.
- ``metric_results`` gains ``duration_kind`` (annual/quarterly/cumulative/
  point_in_time; NULL = legacy unknown, never assumed) and its unique key
  covers period_type + duration_kind. ``risk_findings`` gains
  ``period_type`` for the same reason.
- Decimal precision review: ``Numeric(20,6)`` silently rounded values with
  more than 6 fractional digits and overflowed weak-currency monetary
  metrics (14 integer digits). Metric/peer values widen to
  ``Numeric(38,12)`` and price OHLC to ``Numeric(28,8)``; the exact value
  also remains in ``evidence_records.result`` text. Application code
  validates fit explicitly instead of relying on DB rounding.
- Snapshot ``created_by_user_id`` becomes a real FK (ON DELETE SET NULL:
  deleting an account anonymises its snapshots, never deletes evidence).
- Preflight checks fail the upgrade closed with a count when existing
  data would violate a new constraint. Nothing is deleted or rewritten
  to make the migration pass; an operator resolves the named rows first.
- Postgres immutability triggers block UPDATE/DELETE on evidence-bearing
  tables. Legitimate migration/recovery/account-deletion transactions
  set ``aidss.immutable_bypass = 'on'`` (SET LOCAL) — see
  ``app.core.db.allow_immutable_mutation``. The two referential
  SET NULL actions (snapshot user, statement supersedes) are allowed.
  SQLite has no equivalent trigger in this migration; ORM
  before_update/before_delete guards cover application writes there.
  Postgres execution verified 2026-12-24 on a disposable PostgreSQL
  18.7 cluster (fresh + legacy upgrade, triggers, constraints,
  precision, concurrency, rollback, downgrade refusals) — see
  docs/remediation/closure-postgres.md. That run found and fixed the
  OLD.<column> UndefinedColumn defect noted in the trigger function.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013_rm04_integrity_versioning"
down_revision: str | None = "0012_metric_period_type"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_IMMUTABLE_TABLES = (
    "financial_statements",
    "analysis_snapshots",
    "evidence_records",
    "metric_results",
    "risk_findings",
    "peer_comparisons",
    "reports",
    "assistant_history",
    "filing_event_checks",
    "filing_events",
)

_TRIGGER_FUNCTION = """
CREATE OR REPLACE FUNCTION aidss_block_immutable_mutation() RETURNS trigger AS $$
BEGIN
    IF current_setting('aidss.immutable_bypass', true) = 'on' THEN
        IF TG_OP = 'DELETE' THEN
            RETURN OLD;
        END IF;
        RETURN NEW;
    END IF;
    -- Table-specific columns are read through to_jsonb, never as
    -- OLD.<column>: this one function serves ten tables, and PL/pgSQL
    -- resolves record fields even when the TG_TABLE_NAME guard does not
    -- match, so OLD.created_by_user_id raised UndefinedColumn on every
    -- other immutable table (found on disposable Postgres 18.7,
    -- 2026-12-24; mutations were still blocked, with the wrong error).
    IF TG_OP = 'UPDATE' AND TG_TABLE_NAME = 'analysis_snapshots'
       AND (to_jsonb(OLD) ->> 'created_by_user_id') IS NOT NULL
       AND (to_jsonb(NEW) ->> 'created_by_user_id') IS NULL
       AND (to_jsonb(OLD) - 'created_by_user_id')
           = (to_jsonb(NEW) - 'created_by_user_id') THEN
        RETURN NEW;
    END IF;
    IF TG_OP = 'UPDATE' AND TG_TABLE_NAME = 'financial_statements'
       AND (to_jsonb(OLD) ->> 'supersedes_id') IS NOT NULL
       AND (to_jsonb(NEW) ->> 'supersedes_id') IS NULL
       AND (to_jsonb(OLD) - 'supersedes_id') = (to_jsonb(NEW) - 'supersedes_id') THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION
        '% is immutable: % blocked; insert a new versioned row instead '
        '(migration/recovery/account deletion must SET LOCAL '
        'aidss.immutable_bypass = ''on'' for the transaction)',
        TG_TABLE_NAME, TG_OP;
END;
$$ LANGUAGE plpgsql;
"""


def _count(sql: str) -> int:
    value = op.get_bind().execute(sa.text(sql)).scalar()
    return int(value or 0)


def _preflight() -> None:
    """Fail closed, naming the blocker, when data violates a new rule."""
    checks = (
        (
            "analysis_snapshots.created_by_user_id rows with no matching users.id",
            "SELECT count(*) FROM analysis_snapshots AS s "
            "WHERE s.created_by_user_id IS NOT NULL AND NOT EXISTS "
            "(SELECT 1 FROM users AS u WHERE u.id = s.created_by_user_id)",
        ),
        (
            "duplicate peer_comparisons (snapshot, target, metric) groups",
            "SELECT count(*) FROM (SELECT 1 FROM peer_comparisons "
            "GROUP BY snapshot_id, target_company_id, metric_id "
            "HAVING count(*) > 1) AS dup",
        ),
        (
            "price_bars violating the OHLC envelope",
            "SELECT count(*) FROM price_bars WHERE high < open OR high < close "
            "OR low > open OR low > close",
        ),
        (
            "price_bars with an unknown adjustment basis",
            "SELECT count(*) FROM price_bars WHERE adjustment IS NOT NULL AND adjustment "
            "NOT IN ('unadjusted', 'split_adjusted', 'dividend_adjusted', "
            "'split_and_dividend_adjusted')",
        ),
        (
            "price_bars with version < 1",
            "SELECT count(*) FROM price_bars WHERE version < 1",
        ),
        (
            "one_time_tokens with an unknown purpose",
            "SELECT count(*) FROM one_time_tokens "
            "WHERE purpose NOT IN ('email_verify', 'password_reset')",
        ),
        (
            "filing_event_checks with an unknown status",
            "SELECT count(*) FROM filing_event_checks WHERE status NOT IN "
            "('events_found', 'none_found', 'not_available')",
        ),
        (
            "filing_events with an unknown kind/item pairing",
            "SELECT count(*) FROM filing_events WHERE NOT ("
            "(kind = 'late_filing_notice' AND item IS NULL) OR "
            "(kind = 'auditor_change' AND item = '4.01') OR "
            "(kind = 'non_reliance_restatement' AND item = '4.02'))",
        ),
    )
    blockers = []
    for label, sql in checks:
        count = _count(sql)
        if count:
            blockers.append(f"{label}: {count}")
    if blockers:
        raise RuntimeError(
            "0013 preflight failed; resolve these rows before upgrading "
            "(nothing was changed): " + "; ".join(blockers)
        )


def upgrade() -> None:
    """Add versioning, constraints, indexes, precision and PG triggers."""
    _preflight()

    # --- financial_statements: lineage/versioning + explicit dates ---
    with op.batch_alter_table("financial_statements") as batch:
        batch.add_column(sa.Column("filing_family", sa.String(16), nullable=True))
        batch.add_column(sa.Column("period_start", sa.Date(), nullable=True))
        batch.add_column(sa.Column("acceptance_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("supersedes_id", sa.String(36), nullable=True))
    op.execute(
        sa.text(
            "UPDATE financial_statements SET filing_family = CASE filing_type "
            "WHEN '10-K/A' THEN '10-K' WHEN '10-Q/A' THEN '10-Q' ELSE filing_type END"
        )
    )
    with op.batch_alter_table("financial_statements") as batch:
        batch.alter_column("filing_family", existing_type=sa.String(16), nullable=False)
        batch.drop_constraint("uq_statements_company_filing_period_provider", type_="unique")
        batch.create_unique_constraint(
            "uq_statements_lineage_version",
            ["company_id", "filing_family", "period_type", "period_end", "provider", "version"],
        )
        batch.create_foreign_key(
            "fk_statements_supersedes",
            "financial_statements",
            ["supersedes_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_check_constraint("ck_statement_version_positive", "version >= 1")
        batch.create_check_constraint(
            "ck_statement_period_bounds",
            "period_start IS NULL OR period_start <= period_end",
        )
        batch.create_check_constraint(
            "ck_statement_period_type", "period_type IN ('annual', 'quarterly')"
        )
        batch.create_check_constraint(
            "ck_statement_filing_type",
            "filing_type IN ('10-K', '10-K/A', '10-Q', '10-Q/A', '8-K', 'annual', 'quarterly')",
        )
    op.create_index(
        "ix_statements_company_type_end_filed",
        "financial_statements",
        ["company_id", "period_type", "period_end", "filed_at"],
    )
    op.create_index("ix_statements_supersedes_id", "financial_statements", ["supersedes_id"])

    # --- metric_results: duration identity + precision ---
    with op.batch_alter_table("metric_results") as batch:
        batch.add_column(sa.Column("duration_kind", sa.String(16), nullable=True))
        batch.drop_constraint(
            "uq_metric_results_snapshot_metric_period_type_version", type_="unique"
        )
        batch.create_unique_constraint(
            "uq_metric_results_snapshot_metric_identity",
            [
                "snapshot_id",
                "metric_id",
                "period_end",
                "period_type",
                "duration_kind",
                "version",
            ],
        )
        batch.create_check_constraint(
            "ck_metric_duration_kind",
            "duration_kind IS NULL OR duration_kind IN "
            "('annual', 'quarterly', 'cumulative', 'point_in_time')",
        )
        batch.alter_column("value", existing_type=sa.Numeric(20, 6), type_=sa.Numeric(38, 12))

    # --- analysis_snapshots: user FK + latest-snapshot indexes ---
    with op.batch_alter_table("analysis_snapshots") as batch:
        batch.create_foreign_key(
            "fk_snapshots_created_by_user",
            "users",
            ["created_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.create_index(
        "ix_snapshots_company_created",
        "analysis_snapshots",
        ["company_id", sa.text("created_at DESC"), sa.text("id DESC")],
    )
    op.create_index(
        "ix_snapshots_user_created",
        "analysis_snapshots",
        ["created_by_user_id", sa.text("created_at DESC")],
    )

    # --- risk_findings / peer_comparisons uniqueness + precision ---
    with op.batch_alter_table("risk_findings") as batch:
        batch.add_column(sa.Column("period_type", sa.String(16), nullable=True))
        batch.create_unique_constraint(
            "uq_risk_snapshot_rule_period",
            ["snapshot_id", "rule_id", "period_end", "period_type", "threshold_version"],
        )
        batch.create_check_constraint(
            "ck_risk_period_type",
            "period_type IS NULL OR period_type IN ('annual', 'quarterly')",
        )
    op.create_index("ix_risk_snapshot_rule", "risk_findings", ["snapshot_id", "rule_id"])
    with op.batch_alter_table("peer_comparisons") as batch:
        batch.create_unique_constraint(
            "uq_peer_snapshot_target_metric",
            ["snapshot_id", "target_company_id", "metric_id"],
        )
        for column in ("peer_median", "peer_min", "peer_max"):
            batch.alter_column(column, existing_type=sa.Numeric(20, 6), type_=sa.Numeric(38, 12))
    op.create_index("ix_peer_snapshot_metric", "peer_comparisons", ["snapshot_id", "metric_id"])

    # --- price_bars: envelope/basis/version checks + precision ---
    with op.batch_alter_table("price_bars") as batch:
        # Bar identity includes adjustment basis (AUD-014): one provider
        # may store unadjusted and adjusted bars for the same date.
        # NULL basis (legacy unknown) stays distinct in the unique key;
        # the repository identity lookup prevents duplicate unknowns.
        batch.drop_constraint("uq_price_bars_instrument_date_provider", type_="unique")
        batch.create_unique_constraint(
            "uq_price_bars_identity",
            ["instrument_id", "trade_date", "provider", "adjustment"],
        )
        batch.create_check_constraint(
            "ck_price_ohlc_envelope",
            "high >= open AND high >= close AND low <= open AND low <= close",
        )
        batch.create_check_constraint(
            "ck_price_adjustment_basis",
            "adjustment IS NULL OR adjustment IN ('unadjusted', 'split_adjusted', "
            "'dividend_adjusted', 'split_and_dividend_adjusted')",
        )
        batch.create_check_constraint("ck_price_version_positive", "version >= 1")
        for column in ("open", "high", "low", "close"):
            batch.alter_column(column, existing_type=sa.Numeric(20, 4), type_=sa.Numeric(28, 8))
    op.create_index(
        "ix_price_instrument_date_provider",
        "price_bars",
        ["instrument_id", "trade_date", "provider"],
    )

    # --- token purpose / filing-event vocabularies ---
    with op.batch_alter_table("one_time_tokens") as batch:
        batch.create_check_constraint(
            "ck_one_time_token_purpose", "purpose IN ('email_verify', 'password_reset')"
        )
    with op.batch_alter_table("filing_event_checks") as batch:
        batch.create_check_constraint(
            "ck_filing_event_check_status",
            "status IN ('events_found', 'none_found', 'not_available')",
        )
    with op.batch_alter_table("filing_events") as batch:
        batch.create_check_constraint(
            "ck_filing_event_kind_item",
            "(kind = 'late_filing_notice' AND item IS NULL) OR "
            "(kind = 'auditor_change' AND item = '4.01') OR "
            "(kind = 'non_reliance_restatement' AND item = '4.02')",
        )
    op.create_index(
        "ix_filing_events_company_date",
        "filing_events",
        ["company_id", sa.text("filing_date DESC")],
    )
    op.create_index(
        "ix_evidence_snapshot_label",
        "evidence_records",
        ["snapshot_id", "output_label"],
    )

    # --- Postgres DB-level immutability (SQLite: ORM guards only) ---
    if op.get_bind().dialect.name == "postgresql":
        op.execute(sa.text(_TRIGGER_FUNCTION))
        for table in _IMMUTABLE_TABLES:
            op.execute(
                sa.text(
                    f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}; "
                    f"CREATE TRIGGER trg_{table}_immutable "
                    f"BEFORE UPDATE OR DELETE ON {table} "
                    "FOR EACH ROW EXECUTE FUNCTION aidss_block_immutable_mutation()"
                )
            )


def downgrade() -> None:
    """Reverse 0013, refusing any step that would lose versioned data."""
    blockers = []
    if _count("SELECT count(*) FROM financial_statements WHERE version > 1"):
        blockers.append("versioned statements (version > 1) exist")
    if _count("SELECT count(*) FROM financial_statements WHERE supersedes_id IS NOT NULL"):
        blockers.append("supersession links exist")
    if _count(
        "SELECT count(*) FROM financial_statements WHERE filing_type IN ('10-K/A', '10-Q/A')"
    ):
        blockers.append("amendment statements exist")
    if _count(
        "SELECT count(*) FROM financial_statements WHERE period_start IS NOT NULL "
        "OR acceptance_at IS NOT NULL OR retrieved_at IS NOT NULL"
    ):
        blockers.append("statement date provenance would be lost")
    if _count("SELECT count(*) FROM metric_results WHERE duration_kind IS NOT NULL"):
        blockers.append("metric duration_kind values would be lost")
    if _count("SELECT count(*) FROM risk_findings WHERE period_type IS NOT NULL"):
        blockers.append("risk period_type values would be lost")
    if _count(
        "SELECT count(*) FROM metric_results WHERE value IS NOT NULL AND value <> round(value, 6)"
    ):
        blockers.append("metric values exceed Numeric(20,6) scale")
    if _count(
        "SELECT count(*) FROM peer_comparisons WHERE "
        "(peer_median IS NOT NULL AND peer_median <> round(peer_median, 6)) OR "
        "(peer_min IS NOT NULL AND peer_min <> round(peer_min, 6)) OR "
        "(peer_max IS NOT NULL AND peer_max <> round(peer_max, 6))"
    ):
        blockers.append("peer values exceed Numeric(20,6) scale")
    if blockers:
        raise RuntimeError("cannot downgrade 0013 without losing data: " + "; ".join(blockers))

    if op.get_bind().dialect.name == "postgresql":
        for table in _IMMUTABLE_TABLES:
            op.execute(sa.text(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}"))
        op.execute(sa.text("DROP FUNCTION IF EXISTS aidss_block_immutable_mutation()"))

    op.drop_index("ix_evidence_snapshot_label", table_name="evidence_records")
    op.drop_index("ix_filing_events_company_date", table_name="filing_events")
    with op.batch_alter_table("filing_events") as batch:
        batch.drop_constraint("ck_filing_event_kind_item", type_="check")
    with op.batch_alter_table("filing_event_checks") as batch:
        batch.drop_constraint("ck_filing_event_check_status", type_="check")
    with op.batch_alter_table("one_time_tokens") as batch:
        batch.drop_constraint("ck_one_time_token_purpose", type_="check")

    op.drop_index("ix_price_instrument_date_provider", table_name="price_bars")
    if _count(
        "SELECT count(*) FROM (SELECT 1 FROM price_bars "
        "GROUP BY instrument_id, trade_date, provider HAVING count(*) > 1) AS dup"
    ):
        raise RuntimeError(
            "cannot downgrade 0013: multiple adjustment bases stored for one "
            "instrument/date/provider would collide on the old unique key"
        )
    with op.batch_alter_table("price_bars") as batch:
        batch.drop_constraint("uq_price_bars_identity", type_="unique")
        batch.create_unique_constraint(
            "uq_price_bars_instrument_date_provider",
            ["instrument_id", "trade_date", "provider"],
        )
        for column in ("open", "high", "low", "close"):
            batch.alter_column(column, existing_type=sa.Numeric(28, 8), type_=sa.Numeric(20, 4))
        batch.drop_constraint("ck_price_version_positive", type_="check")
        batch.drop_constraint("ck_price_adjustment_basis", type_="check")
        batch.drop_constraint("ck_price_ohlc_envelope", type_="check")

    op.drop_index("ix_peer_snapshot_metric", table_name="peer_comparisons")
    with op.batch_alter_table("peer_comparisons") as batch:
        for column in ("peer_median", "peer_min", "peer_max"):
            batch.alter_column(column, existing_type=sa.Numeric(38, 12), type_=sa.Numeric(20, 6))
        batch.drop_constraint("uq_peer_snapshot_target_metric", type_="unique")
    op.drop_index("ix_risk_snapshot_rule", table_name="risk_findings")
    with op.batch_alter_table("risk_findings") as batch:
        batch.drop_constraint("ck_risk_period_type", type_="check")
        batch.drop_constraint("uq_risk_snapshot_rule_period", type_="unique")
        batch.drop_column("period_type")

    op.drop_index("ix_snapshots_user_created", table_name="analysis_snapshots")
    op.drop_index("ix_snapshots_company_created", table_name="analysis_snapshots")
    with op.batch_alter_table("analysis_snapshots") as batch:
        batch.drop_constraint("fk_snapshots_created_by_user", type_="foreignkey")

    with op.batch_alter_table("metric_results") as batch:
        batch.alter_column("value", existing_type=sa.Numeric(38, 12), type_=sa.Numeric(20, 6))
        batch.drop_constraint("ck_metric_duration_kind", type_="check")
        batch.drop_constraint("uq_metric_results_snapshot_metric_identity", type_="unique")
        batch.create_unique_constraint(
            "uq_metric_results_snapshot_metric_period_type_version",
            ["snapshot_id", "metric_id", "period_end", "period_type", "version"],
        )
        batch.drop_column("duration_kind")

    op.drop_index("ix_statements_supersedes_id", table_name="financial_statements")
    op.drop_index("ix_statements_company_type_end_filed", table_name="financial_statements")
    with op.batch_alter_table("financial_statements") as batch:
        batch.drop_constraint("ck_statement_filing_type", type_="check")
        batch.drop_constraint("ck_statement_period_type", type_="check")
        batch.drop_constraint("ck_statement_period_bounds", type_="check")
        batch.drop_constraint("ck_statement_version_positive", type_="check")
        batch.drop_constraint("fk_statements_supersedes", type_="foreignkey")
        batch.drop_constraint("uq_statements_lineage_version", type_="unique")
        batch.create_unique_constraint(
            "uq_statements_company_filing_period_provider",
            ["company_id", "filing_type", "period_end", "provider"],
        )
        batch.drop_column("supersedes_id")
        batch.drop_column("version")
        batch.drop_column("retrieved_at")
        batch.drop_column("acceptance_at")
        batch.drop_column("period_start")
        batch.drop_column("filing_family")
