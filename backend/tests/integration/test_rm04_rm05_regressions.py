"""RM-04/RM-05 regression tests for AUD-008/012/013/014/024/025/026/027/040.

All provider traffic is offline fakes. Database execution here is SQLite;
Postgres-only trigger/varchar/Numeric behaviour is intentionally not
claimed from these tests.
"""

import hashlib
import threading
import time
from collections.abc import Callable, Generator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal

import httpx
import pytest
from alembic.config import Config
from pydantic import ValidationError
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.contracts.canonical import FinancialStatement, PriceBar
from app.contracts.evidence import Evidence
from app.contracts.macro import MacroIndicator, MacroSnapshot, MacroUnavailable
from app.contracts.metrics import MetricResult
from app.core.config import load_domain_config, settings
from app.core.decimal_precision import validate_decimal_fits
from app.modules.m1_acquisition import repository as m1_repository
from app.modules.m1_acquisition.adapters.bea_macro_source import BeaMacroSource
from app.modules.m1_acquisition.adapters.sec_edgar_client import SecEdgarClient
from app.modules.m1_acquisition.domain.edgar_parser import (
    XBRL_CONCEPT_MAP,
    parse_submissions_and_facts,
)
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError, ProviderFetchError
from app.modules.m1_acquisition.domain.filing_events import (
    FilingEventConfig,
    detect_filing_events,
)
from app.modules.m1_acquisition.domain.macro_service import MacroService
from app.modules.m2_validation.api import ImmutabilityError
from app.modules.m2_validation.domain.rules_business import (
    SIGNED_LINE_ITEM_SEMANTICS,
    UNSIGNED_LINE_ITEM_SEMANTICS,
    rule_val_007_non_negative_unsigned_items,
)
from app.modules.m2_validation.domain.rules_consistency import (
    rule_val_014_detect_duplicates,
    rule_val_015_detect_mis_scaling,
)
from app.modules.m2_validation.models import (
    AnalysisSnapshotRow,
    CompanyRow,
    EvidenceRecordRow,
    ExchangeRow,
    FinancialStatementRow,
    InstrumentRow,
    MarketRow,
)
from app.modules.m3_analysis import repository as m3_repository
from app.modules.m4_risk import repository as m4_repository
from app.modules.m11_accounts.models import UserRow
from app.modules.m11_accounts.repository import delete_user_and_tokens

pytestmark = pytest.mark.integration

BACKEND_DIR = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
NOW_SQL = NOW.isoformat()  # raw SQLite binds: avoid deprecated datetime adapter
COMPANY_ID = "comp-rm"
INSTRUMENT_ID = "inst-rm"
USER_ID = "user-rm"


def _enable_sqlite_foreign_keys(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _pragma(dbapi_connection: object, _record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


def _alembic_config(db_url: str, monkeypatch: pytest.MonkeyPatch) -> Config:
    monkeypatch.setattr(settings, "database_url", db_url)
    return Config(str(BACKEND_DIR / "alembic.ini"))


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Session, None, None]:
    """Fresh head-schema SQLite session with FK enforcement enabled."""
    db_url = f"sqlite:///{tmp_path / 'rm04_rm05.db'}"
    command.upgrade(_alembic_config(db_url, monkeypatch), "head")
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    _enable_sqlite_foreign_keys(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with factory() as session:
        session.add_all(
            [
                MarketRow(code="US", name="United States", currency="USD", created_at=NOW),
                ExchangeRow(mic="XNAS", name="Nasdaq", market_code="US", created_at=NOW),
            ]
        )
        session.flush()
        session.add_all(
            [
                CompanyRow(
                    id=COMPANY_ID,
                    name="RM Test Company",
                    sector="Technology",
                    market_code="US",
                    fiscal_year_end_month=12,
                    external_ids={},
                    created_at=NOW,
                ),
                InstrumentRow(
                    id=INSTRUMENT_ID,
                    company_id=COMPANY_ID,
                    ticker="RMTEST",
                    exchange_mic="XNAS",
                    currency="USD",
                    created_at=NOW,
                ),
                UserRow(
                    id=USER_ID,
                    name="RM User",
                    email="rm@example.test",
                    password_hash="not-a-real-hash",
                    role="User",
                    bio="",
                    language_preference="en",
                    email_verified=True,
                    is_active=True,
                    failed_login_count=0,
                    locked_until=None,
                    created_at=NOW,
                ),
            ]
        )
        session.commit()
        yield session
    engine.dispose()


def _evidence(
    *, source: str = "SEC_EDGAR", filing_or_field: str = "accn-rm", version: str = "1.0.0"
) -> Evidence:
    return Evidence(
        source=source,
        filing_or_field=filing_or_field,
        formula="provider value",
        inputs={},
        timestamp=NOW,
        version=version,
        result="100",
        output_label="system_calculated",
    )


def _metric(
    value: str,
    *,
    period_end: date,
    period_type: Literal["annual", "quarterly"] | None,
    duration_kind: Literal["annual", "quarterly", "cumulative", "point_in_time"] | None,
    evidence: Evidence | None = None,
) -> MetricResult:
    return MetricResult(
        metric_id="MET-RM",
        name="RM metric",
        company_id=COMPANY_ID,
        period_end=period_end,
        status="computed",
        value=Decimal(value),
        unit="ratio",
        reason="",
        version="1.0.0",
        period_type=period_type,
        duration_kind=duration_kind,
        evidence=evidence or _evidence(),
    )


def _statement(
    statement_id: str,
    *,
    filing_type: Literal["10-K", "10-K/A", "10-Q", "10-Q/A"] = "10-K",
    period_type: Literal["annual", "quarterly"] = "annual",
    period_end: date = date(2025, 12, 31),
    filed_at: datetime = datetime(2026, 2, 1, tzinfo=UTC),
    revenue: str = "100",
    filing_reference: str = "accn-original",
    items: dict[str, Decimal] | None = None,
) -> FinancialStatement:
    return FinancialStatement(
        statement_id=statement_id,
        company_id=COMPANY_ID,
        filing_type=filing_type,
        period_end=period_end,
        period_type=period_type,
        currency="USD",
        provider="SEC_EDGAR",
        filing_reference=filing_reference,
        filed_at=filed_at,
        items=items if items is not None else {"revenue": Decimal(revenue)},
        period_start=(
            date(period_end.year, 1, 1)
            if period_type == "annual"
            else date(period_end.year, ((period_end.month - 1) // 3) * 3 + 1, 1)
        ),
        acceptance_at=filed_at + timedelta(hours=1),
        retrieved_at=filed_at + timedelta(days=1),
    )


def _bar(
    *,
    instrument_id: str = INSTRUMENT_ID,
    provider: str = "provider-a",
    adjustment: Literal[
        "unadjusted", "split_adjusted", "dividend_adjusted", "split_and_dividend_adjusted"
    ]
    | None = "unadjusted",
    close: str = "10",
    high: str = "11",
    open_: str = "10",
    low: str = "9",
    version: int | None = None,
) -> PriceBar:
    return PriceBar(
        instrument_id=instrument_id,
        company_id=COMPANY_ID,
        trade_date=date(2026, 12, 22),
        currency="USD",
        open=Decimal(open_),
        high=Decimal(high),
        low=Decimal(low),
        close=Decimal(close),
        volume=100,
        provider=provider,
        adjustment=adjustment,
        retrieved_at=NOW,
        version=version,
    )


def _assert_integrity_error(db: Session, sql: str, params: dict[str, object]) -> None:
    with pytest.raises(IntegrityError):
        db.execute(text(sql), params)
        db.commit()
    db.rollback()


# --- AUD-008 / AUD-012: metric identity, evidence capacity, precision ---


def test_metric_identities_reload_and_trend_only_within_exact_identity(db: Session) -> None:
    """Annual/quarterly/cumulative/point/unknown rows never trend together."""
    previous_end = date(2024, 12, 31)
    latest_end = date(2025, 12, 31)
    identities: list[
        tuple[
            Literal["annual", "quarterly"] | None,
            Literal["annual", "quarterly", "cumulative", "point_in_time"] | None,
            str,
            str,
        ]
    ] = [
        ("annual", "annual", "10", "12"),
        ("quarterly", "quarterly", "3", "4"),
        ("quarterly", "cumulative", "9", "11"),
        ("annual", "point_in_time", "20", "21"),
        (None, None, "30", "31"),
    ]
    results: list[MetricResult] = []
    for period_type, duration_kind, previous, latest in identities:
        results.append(
            _metric(
                previous,
                period_end=previous_end,
                period_type=period_type,
                duration_kind=duration_kind,
            )
        )
        results.append(
            _metric(
                latest,
                period_end=latest_end,
                period_type=period_type,
                duration_kind=duration_kind,
            )
        )
    m3_repository.save_metric_results(db, COMPANY_ID, results)

    loaded = m3_repository.list_latest_metric_results(db, COMPANY_ID)
    latest_by_identity = {
        (row.period_type, row.duration_kind): row for row in loaded if row.period_end == latest_end
    }
    assert latest_by_identity[("annual", "annual")].previous_value == Decimal("10")
    # AUD-009: quarterly/cumulative rows a year apart have missing
    # intervening quarters; the gap is never bridged into a trend.
    assert latest_by_identity[("quarterly", "quarterly")].previous_value is None
    assert latest_by_identity[("quarterly", "cumulative")].previous_value is None
    assert latest_by_identity[("annual", "point_in_time")].previous_value == Decimal("20")
    # Legacy unknown identity is retained as unknown and never trended.
    assert latest_by_identity[(None, None)].previous_value is None

    singular = m3_repository.get_latest_metric_result(db, COMPANY_ID, "MET-RM")
    assert singular is not None
    assert (singular.period_type, singular.duration_kind) == ("annual", "annual")
    assert singular.value == Decimal("12")
    assert singular.previous_value == Decimal("10")


def test_evidence_max_size_round_trip_and_explicit_over_limit_errors(db: Session) -> None:
    """AUD-012: 1000/1000/256 evidence round-trips; over-limit fails explicitly."""
    evidence = _evidence(source="s" * 1000, filing_or_field="f" * 1000, version="v" * 256)
    m3_repository.save_metric_results(
        db,
        COMPANY_ID,
        [
            _metric(
                "1.1000000000000",
                period_end=date(2025, 12, 31),
                period_type="annual",
                duration_kind="annual",
                evidence=evidence,
            )
        ],
    )
    loaded = m3_repository.list_latest_metric_results(db, COMPANY_ID)[0]
    assert len(loaded.evidence.source) == 1000
    assert len(loaded.evidence.filing_or_field) == 1000
    assert len(loaded.evidence.version) == 256

    with pytest.raises(ValidationError):
        _evidence(source="s" * 1001)
    bypassed = _metric(
        "1",
        period_end=date(2025, 12, 31),
        period_type="annual",
        duration_kind="annual",
        evidence=evidence.model_copy(update={"source": "s" * 1001}),
    )
    with pytest.raises(ValueError, match="evidence.source exceeds 1000"):
        m3_repository.save_metric_results(db, COMPANY_ID, [bypassed])

    over_scale = _metric(
        "1.0000000000001",
        period_end=date(2025, 12, 31),
        period_type="annual",
        duration_kind="annual",
    )
    with pytest.raises(ValueError, match="more than 12 fractional digits"):
        m3_repository.save_metric_results(db, COMPANY_ID, [over_scale])


@pytest.mark.parametrize(
    ("value", "precision", "scale", "fits"),
    [
        (Decimal("12345678901234567890123456.123456789012"), 38, 12, True),
        (Decimal("0.376470588235"), 38, 12, True),
        (Decimal("1.0000000000001"), 38, 12, False),
        (Decimal("123456789012345678901234567.1"), 38, 12, False),
        (Decimal("12345678901234567890.12345678"), 28, 8, True),
        (Decimal("1.123456789"), 28, 8, False),
        (Decimal("NaN"), 38, 12, False),
    ],
)
def test_decimal_precision_validation_never_silently_rounds(
    value: Decimal, precision: int, scale: int, fits: bool
) -> None:
    """AUD-025 precision review: exact fit only, trailing zeros excepted."""
    if fits:
        validate_decimal_fits(value, precision=precision, scale=scale, field="value")
    else:
        with pytest.raises(ValueError):
            validate_decimal_fits(value, precision=precision, scale=scale, field="value")


# --- AUD-024: versioning, cutoff, immutability, transactions ---


def test_restatement_and_amendment_version_without_overwriting_snapshot(db: Session) -> None:
    """Original evidence survives; identical ingest is idempotent; cutoff is exact."""
    original = _statement("stmt-original")
    assert m1_repository.insert_statements_if_absent(db, [original]) == (1, 0)
    db.commit()
    m3_repository.save_metric_results(
        db,
        COMPANY_ID,
        [
            _metric(
                "100",
                period_end=date(2025, 12, 31),
                period_type="annual",
                duration_kind="annual",
            )
        ],
    )

    assert m1_repository.insert_statements_if_absent(db, [original]) == (0, 1)
    restatement = _statement(
        "stmt-original",
        filed_at=datetime(2026, 3, 1, tzinfo=UTC),
        revenue="110",
    )
    amendment = _statement(
        "stmt-amendment",
        filing_type="10-K/A",
        filed_at=datetime(2026, 4, 1, tzinfo=UTC),
        revenue="120",
        filing_reference="accn-amendment",
    )
    assert m1_repository.insert_statements_if_absent(db, [amendment, restatement]) == (2, 0)
    db.commit()

    history = sorted(
        m1_repository.list_statements_for_company(db, COMPANY_ID), key=lambda row: row.version
    )
    assert [row.version for row in history] == [1, 2, 3]
    assert [row.items["revenue"] for row in history] == [
        Decimal("100"),
        Decimal("110"),
        Decimal("120"),
    ]
    assert history[0].supersedes_statement_id is None
    assert history[1].supersedes_statement_id == history[0].statement_id
    assert history[2].supersedes_statement_id == history[1].statement_id
    assert history[2].is_amendment is True

    latest = m1_repository.list_statements_for_company(db, COMPANY_ID, latest_only=True)
    assert [(row.version, row.items["revenue"]) for row in latest] == [(3, Decimal("120"))]
    before_restatement = m1_repository.list_statements_for_company(
        db, COMPANY_ID, cutoff=datetime(2026, 2, 15, tzinfo=UTC)
    )
    assert [(row.version, row.items["revenue"]) for row in before_restatement] == [
        (1, Decimal("100"))
    ]
    before_amendment = m1_repository.list_statements_for_company(
        db, COMPANY_ID, cutoff=datetime(2026, 3, 15, tzinfo=UTC)
    )
    assert [(row.version, row.items["revenue"]) for row in before_amendment] == [
        (2, Decimal("110"))
    ]

    snapshot_metric = m3_repository.list_latest_metric_results(db, COMPANY_ID)[0]
    assert snapshot_metric.value == Decimal("100")
    assert snapshot_metric.evidence.result == "100"


def test_concurrent_identical_statement_ingestion_has_one_winner(db: Session) -> None:
    """Two writers racing one lineage store one row; the loser is skipped."""
    bind = db.get_bind()
    factory = sessionmaker(bind=bind, autoflush=False, autocommit=False)
    outcomes: list[tuple[int, int]] = []
    errors: list[BaseException] = []

    def ingest() -> None:
        try:
            with factory() as session:
                outcomes.append(
                    m1_repository.insert_statements_if_absent(session, [_statement("stmt-race")])
                )
                session.commit()
        except BaseException as exc:  # surfaced by assertion below
            errors.append(exc)

    threads = [threading.Thread(target=ingest) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert sorted(outcomes) == [(0, 1), (1, 0)]
    assert len(m1_repository.list_statements_for_company(db, COMPANY_ID)) == 1


def test_transaction_rollback_leaves_no_partial_statement_or_snapshot(db: Session) -> None:
    """Rollback removes uncommitted statement work; invalid metrics write nothing."""
    m1_repository.insert_statements_if_absent(db, [_statement("stmt-rollback")])
    db.rollback()
    assert m1_repository.list_statements_for_company(db, COMPANY_ID) == []

    with pytest.raises(ValueError):
        m3_repository.save_metric_results(
            db,
            COMPANY_ID,
            [
                _metric(
                    "1.0000000000001",
                    period_end=date(2025, 12, 31),
                    period_type="annual",
                    duration_kind="annual",
                )
            ],
        )
    assert db.scalar(text("SELECT count(*) FROM analysis_snapshots")) == 0
    assert db.scalar(text("SELECT count(*) FROM evidence_records")) == 0
    assert db.scalar(text("SELECT count(*) FROM metric_results")) == 0


def test_orm_before_update_and_before_delete_block_immutable_rows(db: Session) -> None:
    """AUD-024 ORM layer: statement and snapshot rows cannot mutate/delete."""
    db.add(
        FinancialStatementRow(
            id="stmt-immutable",
            company_id=COMPANY_ID,
            filing_type="10-K",
            filing_family="10-K",
            period_end=date(2025, 12, 31),
            period_type="annual",
            currency="USD",
            provider="SEC_EDGAR",
            filing_reference="accn-immutable",
            filed_at=NOW,
            items={"revenue": "100"},
            item_sources={},
            version=1,
            created_at=NOW,
        )
    )
    db.add(
        AnalysisSnapshotRow(
            id="snap-immutable",
            company_id=COMPANY_ID,
            created_by_user_id=USER_ID,
            schema_version="1.0.0",
            contract_version="1.0.0",
            created_at=NOW,
        )
    )
    db.commit()

    statement = db.get(FinancialStatementRow, "stmt-immutable")
    assert statement is not None
    statement.items = {"revenue": "999"}
    with pytest.raises(ImmutabilityError):
        db.flush()
    db.rollback()

    statement = db.get(FinancialStatementRow, "stmt-immutable")
    assert statement is not None
    db.delete(statement)
    with pytest.raises(ImmutabilityError):
        db.flush()
    db.rollback()

    snapshot = db.get(AnalysisSnapshotRow, "snap-immutable")
    assert snapshot is not None
    db.delete(snapshot)
    with pytest.raises(ImmutabilityError):
        db.flush()
    db.rollback()


def test_reflection_sees_live_ddl_without_permanent_table_cache(db: Session) -> None:
    """AUD-040: M1/M3/M4 reflection is fresh after a live DDL change."""
    assert "rm_probe" not in m1_repository._get_tables(db)["financial_statements"].c
    assert "rm_probe" not in m3_repository._get_tables(db)["metric_results"].c
    assert "rm_probe" not in m4_repository._get_tables(db)["risk_findings"].c
    db.execute(text("ALTER TABLE financial_statements ADD COLUMN rm_probe TEXT"))
    db.execute(text("ALTER TABLE metric_results ADD COLUMN rm_probe TEXT"))
    db.execute(text("ALTER TABLE risk_findings ADD COLUMN rm_probe TEXT"))
    db.commit()
    assert "rm_probe" in m1_repository._get_tables(db)["financial_statements"].c
    assert "rm_probe" in m3_repository._get_tables(db)["metric_results"].c
    assert "rm_probe" in m4_repository._get_tables(db)["risk_findings"].c


# --- AUD-025: constraints, FK/deletion, vocabularies, price identity ---


def _seed_snapshot_and_evidence(db: Session) -> None:
    db.add(
        AnalysisSnapshotRow(
            id="snap-rm",
            company_id=COMPANY_ID,
            created_by_user_id=USER_ID,
            schema_version="1.0.0",
            contract_version="1.0.0",
            created_at=NOW,
        )
    )
    db.add(
        EvidenceRecordRow(
            id="ev-rm",
            snapshot_id="snap-rm",
            source="SEC_EDGAR",
            filing_or_field="accn-rm",
            formula="provider value",
            inputs={},
            timestamp=NOW,
            version="1.0.0",
            result="100",
            output_label="system_calculated",
            contract_version="1.0.0",
            created_at=NOW,
        )
    )
    db.commit()


def test_snapshot_user_fk_and_account_deletion_retains_evidence(db: Session) -> None:
    """Orphan snapshot users fail; account deletion SET NULLs ownership only."""
    _assert_integrity_error(
        db,
        "INSERT INTO analysis_snapshots "
        "(id, company_id, created_by_user_id, schema_version, contract_version, "
        "created_at) "
        "VALUES ('snap-orphan', :company, 'missing-user', '1', '1', :now)",
        {"company": COMPANY_ID, "now": NOW_SQL},
    )
    _seed_snapshot_and_evidence(db)
    delete_user_and_tokens(db, USER_ID)
    db.commit()
    row = db.execute(
        text(
            "SELECT s.created_by_user_id, count(e.id) FROM analysis_snapshots s "
            "LEFT JOIN evidence_records e ON e.snapshot_id = s.id WHERE s.id = 'snap-rm' "
            "GROUP BY s.created_by_user_id"
        )
    ).one()
    assert row[0] is None
    assert row[1] == 1


def test_statement_lineage_unique_key_allows_versions_and_period_types(db: Session) -> None:
    """Exact lineage/version duplicates fail; v2 and quarterly coexist."""
    base = {
        "company_id": COMPANY_ID,
        "filing_type": "10-K",
        "filing_family": "10-K",
        "period_end": date(2025, 12, 31),
        "period_type": "annual",
        "currency": "USD",
        "provider": "SEC_EDGAR",
        "filing_reference": "accn-lineage",
        "filed_at": NOW,
        "items": {"revenue": "100"},
        "item_sources": {},
        "created_at": NOW,
    }
    db.add(FinancialStatementRow(id="stmt-lineage-v1", version=1, **base))
    db.add(FinancialStatementRow(id="stmt-lineage-v2", version=2, **base))
    db.add(
        FinancialStatementRow(
            id="stmt-lineage-quarterly",
            version=1,
            **{
                **base,
                "filing_type": "10-Q",
                "filing_family": "10-Q",
                "period_type": "quarterly",
            },
        )
    )
    db.commit()
    db.add(FinancialStatementRow(id="stmt-lineage-duplicate", version=1, **base))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_risk_peer_price_token_and_filing_event_constraints(db: Session) -> None:
    """AUD-025 uniqueness/check vocabularies fail closed without blocking variants."""
    _seed_snapshot_and_evidence(db)
    risk_sql = (
        "INSERT INTO risk_findings "
        "(id, snapshot_id, company_id, evidence_id, rule_id, name, period_end, period_type, "
        "label, triggered, threshold_version, affected_periods, reason, created_at) VALUES "
        "(:id, 'snap-rm', :company, 'ev-rm', 'RULE-RM', 'RM risk', '2025-12-31', "
        ":period_type, 'neutral_observation', 0, 'v1', '[]', 'reason', :now)"
    )
    db.execute(
        text(risk_sql),
        {"id": "risk-annual", "company": COMPANY_ID, "period_type": "annual", "now": NOW_SQL},
    )
    db.execute(
        text(risk_sql),
        {"id": "risk-quarterly", "company": COMPANY_ID, "period_type": "quarterly", "now": NOW_SQL},
    )
    db.commit()
    _assert_integrity_error(
        db,
        risk_sql,
        {"id": "risk-duplicate", "company": COMPANY_ID, "period_type": "annual", "now": NOW_SQL},
    )
    _assert_integrity_error(
        db,
        risk_sql,
        {"id": "risk-invalid", "company": COMPANY_ID, "period_type": "monthly", "now": NOW_SQL},
    )

    peer_sql = (
        "INSERT INTO peer_comparisons "
        "(id, snapshot_id, target_company_id, evidence_id, metric_id, name, target_position, "
        "peer_median, peer_min, peer_max, status, reason, fiscal_year_mismatch_flagged, "
        "peer_company_ids, peer_values, created_at) VALUES "
        "(:id, 'snap-rm', :company, 'ev-rm', 'MET-RM', 'RM metric', 'at_median', "
        "1, 0, 2, 'comparable', '', 0, '[]', '[]', :now)"
    )
    db.execute(text(peer_sql), {"id": "peer-1", "company": COMPANY_ID, "now": NOW_SQL})
    db.commit()
    _assert_integrity_error(
        db, peer_sql, {"id": "peer-duplicate", "company": COMPANY_ID, "now": NOW_SQL}
    )

    price_sql = (
        "INSERT INTO price_bars "
        "(id, instrument_id, company_id, trade_date, currency, open, high, low, close, "
        "volume, provider, adjustment, retrieved_at, version, created_at) VALUES "
        "(:id, :instrument, :company, '2026-12-22', 'USD', 10, :high, 9, :close, "
        "100, 'provider-a', :adjustment, :now, :version, :now)"
    )
    valid_price = {
        "instrument": INSTRUMENT_ID,
        "company": COMPANY_ID,
        "high": "11",
        "close": "10",
        "adjustment": "unadjusted",
        "version": 1,
        "now": NOW_SQL,
    }
    db.execute(text(price_sql), {"id": "price-1", **valid_price})
    db.execute(
        text(price_sql),
        {"id": "price-adjusted", **valid_price, "adjustment": "split_adjusted"},
    )
    db.commit()
    _assert_integrity_error(db, price_sql, {"id": "price-duplicate", **valid_price})
    _assert_integrity_error(
        db,
        price_sql,
        {"id": "price-envelope", **valid_price, "adjustment": "dividend_adjusted", "close": "12"},
    )
    _assert_integrity_error(
        db,
        price_sql,
        {"id": "price-basis", **valid_price, "adjustment": "mystery_basis"},
    )
    _assert_integrity_error(
        db,
        price_sql,
        {"id": "price-version", **valid_price, "adjustment": "dividend_adjusted", "version": 0},
    )

    _assert_integrity_error(
        db,
        "INSERT INTO one_time_tokens "
        "(id, token_hash, user_id, purpose, expires_at, used_at, created_at) "
        "VALUES ('token-bad', 'hash-bad', :user, 'login', :now, NULL, :now)",
        {"user": USER_ID, "now": NOW_SQL},
    )
    _assert_integrity_error(
        db,
        "INSERT INTO filing_event_checks "
        "(id, company_id, observation_id, observation_version, status, checked_from, "
        "checked_to, checked_at, source, created_at) VALUES "
        "('check-bad', :company, 'OBS-001', 'v1', 'maybe', NULL, NULL, :now, 'SEC_EDGAR', :now)",
        {"company": COMPANY_ID, "now": NOW_SQL},
    )
    db.execute(
        text(
            "INSERT INTO filing_event_checks "
            "(id, company_id, observation_id, observation_version, status, checked_from, "
            "checked_to, checked_at, source, created_at) VALUES "
            "('check-rm', :company, 'OBS-001', 'v1', 'events_found', '2026-01-01', "
            "'2026-12-01', :now, 'SEC_EDGAR', :now)"
        ),
        {"company": COMPANY_ID, "now": NOW_SQL},
    )
    db.commit()
    _assert_integrity_error(
        db,
        "INSERT INTO filing_events "
        "(id, check_id, company_id, kind, form, item, filing_date, report_date, "
        "accession_number, filing_url, source, created_at) VALUES "
        "('event-bad', 'check-rm', :company, 'auditor_change', '8-K', '4.02', "
        "'2026-12-01', NULL, '0000000001-26-000001', 'https://example.test', "
        "'SEC_EDGAR', :now)",
        {"company": COMPANY_ID, "now": NOW_SQL},
    )


def test_price_repository_basis_identity_correction_and_precision(db: Session) -> None:
    """AUD-014/025: basis is identity; correction bumps only that basis."""
    unadjusted = _bar()
    adjusted = _bar(adjustment="split_adjusted", close="5", high="6", open_="5", low="4")
    assert m1_repository.upsert_price_bars(db, [unadjusted, adjusted], INSTRUMENT_ID) == (2, 0)
    db.commit()
    assert m1_repository.upsert_price_bars(db, [unadjusted], INSTRUMENT_ID) == (0, 1)
    corrected = _bar(close="10.5")
    assert m1_repository.upsert_price_bars(db, [corrected], INSTRUMENT_ID) == (1, 0)
    db.commit()
    rows = db.execute(
        text("SELECT adjustment, close, version FROM price_bars ORDER BY adjustment")
    ).all()
    assert [(row[0], Decimal(str(row[1])), row[2]) for row in rows] == [
        ("split_adjusted", Decimal("5"), 1),
        ("unadjusted", Decimal("10.5"), 2),
    ]

    with pytest.raises(ValueError, match="more than 8 fractional digits"):
        m1_repository.upsert_price_bars(
            db,
            [
                _bar(
                    adjustment="dividend_adjusted",
                    close="1.123456789",
                    high="2",
                    open_="1",
                    low="1",
                )
            ],
            INSTRUMENT_ID,
        )
    with pytest.raises(IntegrityError):
        m1_repository.upsert_price_bars(
            db, [_bar(adjustment="dividend_adjusted", close="12", high="11")], INSTRUMENT_ID
        )
        db.commit()
    db.rollback()


# --- Migration verification (SQLite execution only) ---


def _seed_representative_0010(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO markets (code, name, currency, created_at) "
                "VALUES ('US', 'United States', 'USD', :now)"
            ),
            {"now": NOW_SQL},
        )
        conn.execute(
            text(
                "INSERT INTO companies "
                "(id, name, sector, market_code, fiscal_year_end_month, external_ids, created_at) "
                "VALUES ('comp-old', 'Old Co', 'Technology', 'US', 12, '{}', :now)"
            ),
            {"now": NOW_SQL},
        )
        conn.execute(
            text(
                "INSERT INTO analysis_snapshots "
                "(id, company_id, created_by_user_id, schema_version, contract_version, "
                "created_at) "
                "VALUES ('snap-old', 'comp-old', NULL, '1', '1', :now)"
            ),
            {"now": NOW_SQL},
        )
        conn.execute(
            text(
                "INSERT INTO evidence_records "
                "(id, snapshot_id, source, filing_or_field, formula, inputs, timestamp, version, "
                "result, output_label, contract_version, created_at) VALUES "
                "('ev-old', 'snap-old', :source, 'field', 'formula', '{}', :now, :version, "
                "'100', 'system_calculated', '1', :now)"
            ),
            {"source": "s" * 500, "version": "v" * 200, "now": NOW_SQL},
        )
        statement_sql = (
            "INSERT INTO financial_statements "
            "(id, company_id, filing_type, period_end, period_type, currency, provider, "
            "filing_reference, filed_at, items, item_sources, created_at) VALUES "
            "(:id, 'comp-old', :filing_type, :period_end, :period_type, 'USD', "
            "'SEC_EDGAR', :reference, :now, '{\"revenue\": \"100\"}', '{}', :now)"
        )
        conn.execute(
            text(statement_sql),
            {
                "id": "stmt-old-annual",
                "filing_type": "10-K",
                "period_end": "2025-12-31",
                "period_type": "annual",
                "reference": "accn-annual",
                "now": NOW_SQL,
            },
        )
        conn.execute(
            text(statement_sql),
            {
                "id": "stmt-old-quarterly",
                "filing_type": "10-Q",
                "period_end": "2025-12-31",
                "period_type": "quarterly",
                "reference": "accn-quarterly",
                "now": NOW_SQL,
            },
        )
        conn.execute(
            text(statement_sql),
            {
                "id": "stmt-old-unambiguous",
                "filing_type": "10-K",
                "period_end": "2024-12-31",
                "period_type": "annual",
                "reference": "accn-2024",
                "now": NOW_SQL,
            },
        )
        metric_sql = (
            "INSERT INTO metric_results "
            "(id, snapshot_id, company_id, evidence_id, metric_id, name, period_end, status, "
            "value, unit, reason, version, created_at) VALUES "
            "(:id, 'snap-old', 'comp-old', 'ev-old', :metric, 'Metric', :period_end, "
            "'computed', 1, 'ratio', '', '1', :now)"
        )
        conn.execute(
            text(metric_sql),
            {
                "id": "metric-ambiguous",
                "metric": "MET-A",
                "period_end": "2025-12-31",
                "now": NOW_SQL,
            },
        )
        conn.execute(
            text(metric_sql),
            {
                "id": "metric-unambiguous",
                "metric": "MET-B",
                "period_end": "2024-12-31",
                "now": NOW_SQL,
            },
        )


def test_migration_fresh_head_downgrade_and_reupgrade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fresh SQLite head has 0013 shape; clean 0013 rollback/re-upgrade works."""
    db_url = f"sqlite:///{tmp_path / 'fresh.db'}"
    cfg = _alembic_config(db_url, monkeypatch)
    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    inspector = inspect(engine)
    assert "duration_kind" in {c["name"] for c in inspector.get_columns("metric_results")}
    assert "filing_family" in {c["name"] for c in inspector.get_columns("financial_statements")}
    assert "ix_snapshots_company_created" in {
        index["name"] for index in inspector.get_indexes("analysis_snapshots")
    }
    evidence_cols = {c["name"]: c for c in inspector.get_columns("evidence_records")}
    assert evidence_cols["source"]["type"].length == 1000
    assert evidence_cols["filing_or_field"]["type"].length == 1000
    assert evidence_cols["version"]["type"].length == 256
    engine.dispose()

    command.downgrade(cfg, "0012_metric_period_type")
    engine = create_engine(db_url)
    assert "duration_kind" not in {c["name"] for c in inspect(engine).get_columns("metric_results")}
    engine.dispose()
    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    assert "duration_kind" in {c["name"] for c in inspect(engine).get_columns("metric_results")}
    engine.dispose()


def test_migration_upgrade_from_0010_backfill_never_assumes_ambiguous_annual(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Representative 0010 data: unambiguous backfills, ambiguous stays NULL."""
    db_url = f"sqlite:///{tmp_path / 'from0010.db'}"
    cfg = _alembic_config(db_url, monkeypatch)
    command.upgrade(cfg, "0010_m11_api_keys")
    engine = create_engine(db_url)
    _seed_representative_0010(engine)
    engine.dispose()

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    with engine.connect() as conn:
        metrics = {
            row[0]: (row[1], row[2])
            for row in conn.execute(
                text("SELECT id, period_type, duration_kind FROM metric_results")
            )
        }
        assert metrics["metric-ambiguous"] == (None, None)
        assert metrics["metric-unambiguous"] == ("annual", None)
        statements = {
            row[0]: (row[1], row[2])
            for row in conn.execute(
                text("SELECT id, filing_family, version FROM financial_statements")
            )
        }
        assert statements["stmt-old-annual"] == ("10-K", 1)
        assert statements["stmt-old-quarterly"] == ("10-Q", 1)
        source_len, version_len = conn.execute(
            text("SELECT length(source), length(version) FROM evidence_records WHERE id='ev-old'")
        ).one()
        assert (source_len, version_len) == (500, 200)
    engine.dispose()


def test_migration_preflight_blocker_fails_closed_before_0013_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Duplicate/orphan legacy data blocks 0013 with counts and no 0013 columns."""
    db_url = f"sqlite:///{tmp_path / 'blocked.db'}"
    cfg = _alembic_config(db_url, monkeypatch)
    command.upgrade(cfg, "0010_m11_api_keys")
    engine = create_engine(db_url)
    _seed_representative_0010(engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE analysis_snapshots SET created_by_user_id='missing-user' "
                "WHERE id='snap-old'"
            )
        )
    engine.dispose()

    with pytest.raises(RuntimeError, match="0013 preflight failed"):
        command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    assert "filing_family" not in {
        c["name"] for c in inspect(engine).get_columns("financial_statements")
    }
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT version_num FROM alembic_version")) == (
            "0012_metric_period_type"
        )
    engine.dispose()


def test_migration_downgrade_refuses_versioned_or_oversized_data_loss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """0013 and 0011 downgrades refuse to discard versioned/oversized rows."""
    db_url = f"sqlite:///{tmp_path / 'downgrade-refusal.db'}"
    cfg = _alembic_config(db_url, monkeypatch)
    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO markets (code, name, currency, created_at) "
                "VALUES ('US', 'United States', 'USD', :now)"
            ),
            {"now": NOW_SQL},
        )
        conn.execute(
            text(
                "INSERT INTO companies "
                "(id, name, sector, market_code, fiscal_year_end_month, external_ids, created_at) "
                "VALUES ('comp-down', 'Down Co', 'Technology', 'US', 12, '{}', :now)"
            ),
            {"now": NOW_SQL},
        )
        conn.execute(
            text(
                "INSERT INTO financial_statements "
                "(id, company_id, filing_type, filing_family, period_end, period_type, currency, "
                "provider, filing_reference, filed_at, items, item_sources, version, created_at) "
                "VALUES ('stmt-down', 'comp-down', '10-K', '10-K', '2025-12-31', 'annual', "
                "'USD', 'SEC_EDGAR', 'accn-down', :now, '{}', '{}', 2, :now)"
            ),
            {"now": NOW_SQL},
        )
    engine.dispose()
    with pytest.raises(RuntimeError, match="cannot downgrade 0013"):
        command.downgrade(cfg, "0012_metric_period_type")

    db_url = f"sqlite:///{tmp_path / 'evidence-downgrade.db'}"
    cfg = _alembic_config(db_url, monkeypatch)
    command.upgrade(cfg, "0010_m11_api_keys")
    engine = create_engine(db_url)
    _seed_representative_0010(engine)
    engine.dispose()
    command.upgrade(cfg, "head")
    with pytest.raises(RuntimeError, match="cannot narrow evidence columns"):
        command.downgrade(cfg, "0010_m11_api_keys")


# --- AUD-013: macro cache classes, isolation, recovery, concurrency ---


class _MacroSource:
    def __init__(
        self,
        outcomes: list[MacroSnapshot | ProviderFetchError],
        *,
        name: str = "BLS",
        ids: tuple[str, ...] = ("cpi_yoy",),
        market_code: str = "US",
        delay: float = 0.0,
    ) -> None:
        self._outcomes = outcomes
        self._name = name
        self._ids = ids
        self._market_code = market_code
        self._delay = delay
        self.calls = 0

    @property
    def source_name(self) -> str:
        return self._name

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        return self._ids

    @property
    def market_code(self) -> str:
        return self._market_code

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        self.calls += 1
        if self._delay:
            time.sleep(self._delay)
        outcome = self._outcomes[min(self.calls - 1, len(self._outcomes) - 1)]
        if isinstance(outcome, ProviderFetchError):
            raise outcome
        return outcome.model_copy(update={"retrieved_at": retrieved_at})


def _macro_indicator(**overrides: object) -> MacroIndicator:
    values: dict[str, object] = {
        "id": "cpi_yoy",
        "source": "BLS",
        "value": "3.1",
        "unit": "percent",
        "period": "2026-11",
        "observed_on": date(2026, 11, 30),
        "retrieved_at": NOW,
        "derived": True,
    }
    values.update(overrides)
    return MacroIndicator(**values)  # type: ignore[arg-type]


def _macro_service(source: _MacroSource, clock: dict[str, float]) -> MacroService:
    return MacroService(
        [source],  # type: ignore[list-item]
        cache_ttl_seconds=100,
        negative_cache_ttl_seconds=10,
        permanent_cache_ttl_seconds=1000,
        rate_limited_cache_ttl_seconds=100,
        authentication_cache_ttl_seconds=200,
        quota_cache_ttl_seconds=500,
        freshness_days={"cpi_yoy": 120},
        plausible_ranges={"cpi_yoy": (Decimal("-10"), Decimal("30"))},
        clock_fn=lambda: clock["now"],
        now_fn=lambda: NOW,
    )


def _unavailable_snapshot(reason: str) -> MacroSnapshot:
    return MacroSnapshot(
        indicators=[],
        unavailable=[MacroUnavailable(id="cpi_yoy", source="BLS", reason_code=reason)],
        retrieved_at=NOW,
    )


@pytest.mark.parametrize(
    ("reason", "ttl"),
    [
        ("not_configured", 1000),
        ("unsupported_market", 1000),
        ("stale_observation", 1000),
        ("implausible_value", 1000),
        ("invalid_observation", 1000),
        ("duplicate_series", 1000),
        ("future_observation", 1000),
        ("insufficient_data", 1000),
        ("source_unavailable", 10),
    ],
)
def test_macro_unavailable_reason_ttl_and_recovery(reason: str, ttl: int) -> None:
    """Permanent macro states do not refetch on the transient 300s-class TTL."""
    clock = {"now": 0.0}
    source = _MacroSource(
        [_unavailable_snapshot(reason), MacroSnapshot(indicators=[_macro_indicator()])]
    )
    service = _macro_service(source, clock)
    first = service.get_snapshot()
    assert {row.id: row.reason_code for row in first.unavailable}["cpi_yoy"] == reason
    clock["now"] = ttl - 1
    service.get_snapshot()
    assert source.calls == 1
    clock["now"] = ttl + 1
    recovered = service.get_snapshot()
    assert source.calls == 2
    assert [row.id for row in recovered.indicators] == ["cpi_yoy"]


@pytest.mark.parametrize(
    ("kind", "reason", "ttl"),
    [
        ("transient", "source_unavailable", 10),
        ("rate_limited", "rate_limited", 100),
        ("authentication_failed", "authentication_failed", 200),
        ("quota_exhausted", "quota_exhausted", 500),
        ("invalid_response", "invalid_observation", 1000),
        ("oversized_response", "invalid_observation", 1000),
        ("not_found", "insufficient_data", 1000),
    ],
)
def test_macro_provider_error_kind_ttl_and_recovery(kind: str, reason: str, ttl: int) -> None:
    """Rate/auth/quota/invalid provider failures keep distinct cache classes."""
    clock = {"now": 0.0}
    source = _MacroSource(
        [
            ProviderFetchError("bls", "safe failure", kind=kind),
            MacroSnapshot(indicators=[_macro_indicator()]),
        ]
    )
    service = _macro_service(source, clock)
    first = service.get_snapshot()
    assert {row.id: row.reason_code for row in first.unavailable}["cpi_yoy"] == reason
    clock["now"] = ttl - 1
    service.get_snapshot()
    assert source.calls == 1
    clock["now"] = ttl + 1
    assert [row.id for row in service.get_snapshot().indicators] == ["cpi_yoy"]
    assert source.calls == 2


@pytest.mark.parametrize(
    ("indicator", "reason"),
    [
        (_macro_indicator(observed_on=date(2020, 1, 31), period="2020-01"), "stale_observation"),
        (_macro_indicator(value="999"), "implausible_value"),
        (_macro_indicator(unit="index"), "invalid_observation"),
        (
            _macro_indicator(observed_on=date(2027, 1, 31), period="2027-01"),
            "future_observation",
        ),
    ],
)
def test_macro_validation_failures_use_permanent_ttl(
    indicator: MacroIndicator, reason: str
) -> None:
    """Stale/implausible/invalid/future fetched data cannot burn BLS quota."""
    clock = {"now": 0.0}
    source = _MacroSource(
        [MacroSnapshot(indicators=[indicator]), MacroSnapshot(indicators=[_macro_indicator()])]
    )
    service = _macro_service(source, clock)
    first = service.get_snapshot()
    assert {row.id: row.reason_code for row in first.unavailable}["cpi_yoy"] == reason
    clock["now"] = 301
    service.get_snapshot()
    assert source.calls == 1
    clock["now"] = 1001
    service.get_snapshot()
    assert source.calls == 2


def test_macro_success_ttl_unsupported_market_and_per_source_isolation() -> None:
    """Success caches long; one transient source never refetches a permanent source."""
    clock = {"now": 0.0}
    bls = _MacroSource([_unavailable_snapshot("stale_observation")])
    treasury_indicator = MacroIndicator(
        id="treasury_2y",
        source="US Treasury",
        value="4.0",
        unit="percent",
        period="2026-12-22",
        observed_on=date(2026, 12, 22),
        retrieved_at=NOW,
        derived=False,
    )
    treasury = _MacroSource(
        [
            MacroSnapshot(
                unavailable=[
                    MacroUnavailable(
                        id="treasury_2y", source="US Treasury", reason_code="source_unavailable"
                    )
                ]
            ),
            MacroSnapshot(indicators=[treasury_indicator]),
        ],
        name="US Treasury",
        ids=("treasury_2y",),
    )
    service = MacroService(
        [bls, treasury],  # type: ignore[list-item]
        cache_ttl_seconds=100,
        negative_cache_ttl_seconds=10,
        permanent_cache_ttl_seconds=1000,
        clock_fn=lambda: clock["now"],
        now_fn=lambda: NOW,
    )
    service.get_snapshot()
    clock["now"] = 11
    recovered = service.get_snapshot()
    assert bls.calls == 1
    assert treasury.calls == 2
    assert [row.id for row in recovered.indicators] == ["treasury_2y"]
    clock["now"] = 50
    service.get_snapshot()
    assert treasury.calls == 2

    unsupported = service.get_snapshot("PK")
    assert unsupported.market_code == "PK"
    assert {row.reason_code for row in unsupported.unavailable} == {"unsupported_market"}
    assert bls.calls == 1 and treasury.calls == 2


def test_macro_concurrent_callers_are_single_flight() -> None:
    """Concurrent macro callers share one in-flight source fetch."""
    clock = {"now": 0.0}
    source = _MacroSource([MacroSnapshot(indicators=[_macro_indicator()])], delay=0.05)
    service = _macro_service(source, clock)
    results: list[MacroSnapshot] = []
    threads = [
        threading.Thread(target=lambda: results.append(service.get_snapshot())) for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert source.calls == 1
    assert len(results) == 4


def test_macro_ttls_and_bea_tables_are_config_driven() -> None:
    """AUD-013/040 config carries TTL classes and fixture-verified BEA tables."""
    cfg = load_domain_config("providers.yaml")
    macro = cfg["macro"]
    assert isinstance(macro, dict)
    assert macro["negative_cache_ttl_seconds"] == 300
    assert macro["permanent_cache_ttl_seconds"] == 21600
    assert macro["rate_limited_cache_ttl_seconds"] == 3600
    assert macro["authentication_cache_ttl_seconds"] == 21600
    assert macro["quota_cache_ttl_seconds"] == 21600
    bea = macro["bea"]
    assert isinstance(bea, dict)
    assert bea["gdp_table"] == "T10101"
    assert bea["pce_table"] == "T20804"


def test_bea_configured_table_ids_are_used_without_live_call() -> None:
    """BEA adapter sends configured table ids to a fake transport only."""
    seen_tables: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_tables.append(str(request.url.params.get("TableName")))
        return httpx.Response(
            200,
            json={"BEAAPI": {"Results": {"Data": []}}},
        )

    source = BeaMacroSource(
        api_key="fake-test-key",
        gdp_table="T10101",
        pce_table="T20804",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep_fn=lambda _seconds: None,
    )
    snapshot = source.fetch_snapshot(NOW)
    assert set(seen_tables) == {"T10101", "T20804"}
    assert {row.reason_code for row in snapshot.unavailable} == {"insufficient_data"}


# --- AUD-026/027: SEC transport, archive isolation, parser dates/amendments ---


def _sec_client(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    max_response_bytes: int | None = None,
    max_archive_files: int | None = None,
    max_retries: int = 0,
    sleep_fn: Callable[[float], None] = lambda _seconds: None,
    clock_fn: Callable[[], float] = lambda: 0.0,
) -> SecEdgarClient:
    return SecEdgarClient(
        user_agent="RM Test test@example.test",
        requests_per_second=10,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep_fn=sleep_fn,
        clock_fn=clock_fn,
        max_response_bytes=max_response_bytes,
        max_archive_files=max_archive_files,
        max_retries=max_retries,
        now_fn=lambda: NOW,
    )


def test_sec_decimal_exactness_and_provenance() -> None:
    """XBRL JSON numbers decode as Decimal, never binary float."""
    body = (
        b'{"facts":{"us-gaap":{"Revenue":{"units":{"USD":'
        b'[{"val":12345678901234567890.123456789}]}}}}}'
    )
    client = _sec_client(lambda _request: httpx.Response(200, content=body))
    payload = client.fetch_company_facts("1")
    facts = payload["facts"]
    assert isinstance(facts, dict)
    value = facts["us-gaap"]["Revenue"]["units"]["USD"][0]["val"]  # type: ignore[index]
    assert value == Decimal("12345678901234567890.123456789")
    provenance = client.last_provenance
    assert provenance is not None
    assert provenance.status_code == 200
    assert provenance.byte_count == len(body)
    assert provenance.sha256 == hashlib.sha256(body).hexdigest()
    assert provenance.retrieved_at == NOW


@pytest.mark.parametrize(
    ("status", "body", "code", "status_code"),
    [
        (404, b"{}", "not_found", 404),
        (429, b"{}", "provider_unavailable", 503),
        (500, b"{}", "provider_unavailable", 503),
        (503, b"{}", "provider_unavailable", 503),
        (200, b"not json", "acquisition_failed", 502),
        (200, b"", "acquisition_failed", 502),
        (200, b"[]", "acquisition_failed", 502),
        (200, b"{}", "acquisition_failed", 502),
    ],
)
def test_sec_provider_acceptance_status_and_payload_failures(
    status: int, body: bytes, code: str, status_code: int
) -> None:
    """SEC 404/429/5xx/malformed/empty/missing-field payloads fail closed."""
    client = _sec_client(lambda _request: httpx.Response(status, content=body))
    with pytest.raises(AcquisitionDomainError) as caught:
        client.fetch_company_facts("1")
    assert caught.value.code == code
    assert caught.value.status_code == status_code


def test_sec_timeout_retry_recovery_rate_limit_and_oversized_body() -> None:
    """Timeouts/429/5xx retry boundedly; oversized bodies fail closed."""
    attempts = {"count": 0}

    def flaky(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise httpx.ReadTimeout("timeout", request=request)
        if attempts["count"] == 2:
            return httpx.Response(429, headers={"Retry-After": "0"}, json={})
        if attempts["count"] == 3:
            return httpx.Response(500, json={})
        return httpx.Response(200, json={"facts": {}})

    sleeps: list[float] = []
    client = _sec_client(flaky, max_retries=3, sleep_fn=sleeps.append)
    assert client.fetch_company_facts("1") == {"facts": {}}
    assert attempts["count"] == 4
    assert len(sleeps) >= 3

    def always_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    timeout_client = _sec_client(always_timeout, max_retries=1)
    with pytest.raises(AcquisitionDomainError) as caught:
        timeout_client.fetch_company_facts("1")
    assert (caught.value.code, caught.value.status_code) == ("provider_unavailable", 503)

    oversized = _sec_client(
        lambda _request: httpx.Response(200, content=b"x" * 2048),
        max_response_bytes=1024,
    )
    with pytest.raises(AcquisitionDomainError) as caught:
        oversized.fetch_company_facts("1")
    assert (caught.value.code, caught.value.status_code) == ("acquisition_failed", 502)


def test_sec_archive_chunk_isolation_alignment_dedupe_and_cap() -> None:
    """One bad archive chunk cannot discard or misalign good archive rows."""
    recent = {
        "form": ["10-K"],
        "filingDate": ["2026-02-01"],
        "reportDate": ["2025-12-31"],
        "accessionNumber": ["0000000001-26-000001"],
        "acceptanceDateTime": ["2026-02-01T12:00:00Z"],
    }
    submissions = {
        "filings": {
            "recent": recent,
            "files": [{"name": "bad.json"}, {"name": "good.json"}, {"name": "extra.json"}],
        }
    }
    good = {
        "form": ["10-K/A", "10-K", "10-K"],
        "filingDate": ["2025-03-01", "2025-02-01", "2026-02-01"],
        "accessionNumber": [
            "0000000001-25-000003",
            "0000000001-25-000002",
            "0000000001-26-000001",
        ],
        # reportDate/acceptanceDateTime deliberately absent: merged rows
        # must pad None rather than shifting the parallel arrays.
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("CIK0000000001.json"):
            return httpx.Response(200, json=submissions)
        if path.endswith("bad.json"):
            return httpx.Response(500, json={})
        if path.endswith("good.json"):
            return httpx.Response(200, json=good)
        return httpx.Response(200, json={"form": ["10-K"], "accessionNumber": ["x"]})

    client = _sec_client(handler, max_archive_files=2)
    payload = client.fetch_submissions("1")
    filings = payload["filings"]
    assert isinstance(filings, dict)
    merged = filings["recent"]
    assert isinstance(merged, dict)
    assert {len(value) for value in merged.values() if isinstance(value, list)} == {3}
    assert merged["form"] == ["10-K", "10-K/A", "10-K"]
    assert merged["reportDate"] == ["2025-12-31", None, None]
    assert client.archive_failures == ["bad.json"]
    assert client.submissions_truncated is True


def test_sec_concurrent_calls_are_paced() -> None:
    """Concurrent SEC calls respect the configured pacing interval."""
    clock = {"now": 0.0}
    sleeps: list[float] = []
    lock = threading.Lock()

    def sleep(seconds: float) -> None:
        with lock:
            sleeps.append(seconds)
            clock["now"] += seconds

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"0": {"cik_str": 1, "ticker": "RM", "title": "RM"}})

    client = _sec_client(handler, sleep_fn=sleep, clock_fn=lambda: clock["now"])
    threads = [threading.Thread(target=client.fetch_company_directory) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(sleeps) >= 0.1


def _parser_payloads() -> tuple[dict[str, object], dict[str, object]]:
    submissions: dict[str, object] = {
        "name": "RM Test Company",
        "sicDescription": "Technology",
        "fiscalYearEnd": "1231",
        "filings": {
            "recent": {
                "form": ["10-K", "10-K/A", "10-Q", "10-Q/A", "10-K", "10-K", "10-K"],
                "filingDate": [
                    "2026-02-01",
                    "2026-03-01",
                    "2026-05-01",
                    "2026-06-01",
                    "2026-02-01",
                    "",
                    "not-a-date",
                ],
                "reportDate": [
                    "2025-12-31",
                    "2025-12-31",
                    "2026-03-31",
                    "2026-03-31",
                    "2025-12-31",
                    "2024-12-31",
                    "2023-12-31",
                ],
                "accessionNumber": [
                    "0000000001-26-000001",
                    "0000000001-26-000002",
                    "0000000001-26-000003",
                    "0000000001-26-000004",
                    "0000000001-26-000001",
                    "0000000001-26-000006",
                    "0000000001-26-000007",
                ],
                "acceptanceDateTime": [
                    "2026-02-01T12:00:00Z",
                    "2026-03-01T12:00:00",
                    None,
                    "invalid",
                    "2026-02-01T12:00:00Z",
                    None,
                    None,
                ],
            }
        },
    }

    def fact(accn: str, start: str, end: str, value: int) -> dict[str, object]:
        return {"accn": accn, "start": start, "end": end, "val": value}

    facts: dict[str, object] = {
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            fact("0000000001-26-000001", "2025-01-01", "2025-12-31", 100),
                            fact("0000000001-26-000002", "2025-01-01", "2025-12-31", 120),
                            fact("0000000001-26-000003", "2026-01-01", "2026-03-31", 30),
                            fact("0000000001-26-000004", "2026-01-01", "2026-03-31", 35),
                        ]
                    }
                }
            }
        }
    }
    return submissions, facts


def test_edgar_parser_amendments_explicit_dates_and_duplicate_accession() -> None:
    """AUD-027: /A forms parse; missing dates skip/flag; no fabricated dates."""
    submissions, facts = _parser_payloads()
    _company, _instrument, statements, flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="RMTEST",
        submissions_payload=submissions,
        facts_payload=facts,
        exchange_mic="XNAS",
    )
    assert [row.filing_type for row in statements] == ["10-K", "10-K/A", "10-Q", "10-Q/A"]
    assert [row.period_type for row in statements] == [
        "annual",
        "annual",
        "quarterly",
        "quarterly",
    ]
    assert statements[0].period_start == date(2025, 1, 1)
    assert statements[0].period_end == date(2025, 12, 31)
    assert statements[0].filed_at == datetime(2026, 2, 1, tzinfo=UTC)
    assert statements[0].acceptance_at == datetime(2026, 2, 1, 12, tzinfo=UTC)
    assert statements[1].acceptance_at == datetime(2026, 3, 1, 12, tzinfo=UTC)
    assert statements[2].acceptance_at is None
    assert statements[3].acceptance_at is None
    assert all(row.retrieved_at is None for row in statements)
    assert all(row.period_end.year != 1970 for row in statements)
    assert {flag.code for flag in flags} >= {"MISSING_FILING_DATE"}


def test_edgar_parser_missing_report_date_never_uses_filing_date() -> None:
    """Missing reportDate skips the statement instead of substituting filingDate."""
    submissions, facts = _parser_payloads()
    recent = submissions["filings"]["recent"]  # type: ignore[index]
    recent["reportDate"] = [None] + recent["reportDate"][1:]  # type: ignore[index]
    _company, _instrument, statements, flags = parse_submissions_and_facts(
        cik10="0000000001",
        ticker="RMTEST",
        submissions_payload=submissions,
        facts_payload=facts,
        exchange_mic="XNAS",
    )
    assert "0000000001-26-000001" not in {row.filing_reference for row in statements}
    assert "MISSING_PERIOD_END" in {flag.code for flag in flags}


@pytest.mark.parametrize(
    ("items", "expected_status", "expected_kinds"),
    [
        (["4.01", "4.02"], "events_found", {"auditor_change", "non_reliance_restatement"}),
        ("4.01,4.02", "events_found", {"auditor_change", "non_reliance_restatement"}),
        (["2.02", "9.01"], "none_found", set()),
        ([4.01], "not_available", set()),
        ({"item": "4.01"}, "not_available", set()),
    ],
)
def test_filing_events_list_items_retain_obs001_scope(
    items: object, expected_status: str, expected_kinds: set[str]
) -> None:
    """AUD-027: list/string items parse; malformed/non-OBS items fail honestly."""
    payload: dict[str, object] = {
        "filings": {
            "recent": {
                "form": ["8-K"],
                "filingDate": ["2026-12-01"],
                "reportDate": ["2026-11-30"],
                "accessionNumber": ["0000000001-26-000040"],
                "items": [items],
                "primaryDocument": ["rm-8k.htm"],
            }
        }
    }
    check = detect_filing_events(
        payload,
        company_id=COMPANY_ID,
        cik="0000000001",
        config=FilingEventConfig(
            version="test",
            late_notice_forms=("NT 10-K", "NT 10-Q"),
            item_forms=("8-K", "8-K/A"),
            items=("4.01", "4.02"),
            lookback_days=None,
        ),
        checked_at=NOW,
    )
    assert check.status == expected_status
    assert {event.kind for event in check.events} == expected_kinds


# --- AUD-014 / AUD-040: duplicate identity, VAL-015, unsigned semantics ---


def test_duplicate_identity_distinguishes_provider_basis_instrument_and_version() -> None:
    """Only exact statement/bar identities duplicate; versions are not duplicates."""
    original = _statement("stmt-dup")
    amendment = _statement(
        "stmt-dup-amendment",
        filing_type="10-K/A",
        filed_at=datetime(2026, 3, 1, tzinfo=UTC),
        filing_reference="accn-amendment",
    )
    exact_statement = _statement("stmt-dup-copy")
    restated_version = _statement("stmt-dup-v2").model_copy(update={"version": 2})
    bars = [
        _bar(),
        _bar(provider="provider-b"),
        _bar(adjustment="split_adjusted"),
        _bar(instrument_id="inst-other"),
        _bar(version=2),
    ]
    flags, duplicate_statements, duplicate_bars = rule_val_014_detect_duplicates(
        [original, amendment, exact_statement, restated_version], bars
    )
    assert set(duplicate_statements) == {2}
    # Same full identity with a newer correction version is still the
    # same stored bar identity, so the second occurrence duplicates.
    assert set(duplicate_bars) == {4}
    assert {flag.code for flag in flags} == {"DUPLICATE_STATEMENT", "DUPLICATE_PRICE_BAR"}


@pytest.mark.parametrize(
    ("earlier", "later"),
    [
        ("0", "5000000"),
        ("0", "-5000000"),
        ("100", "-5000000"),
        ("-100", "5000000"),
        ("100000", "-500000000"),
        ("-100000", "500000000"),
    ],
)
def test_val015_near_breakeven_signed_swings_are_not_scale_errors(earlier: str, later: str) -> None:
    """Zero/small profit-loss swings and large sign crossings stay legitimate."""
    statements = [
        _statement(
            "stmt-earlier",
            period_end=date(2024, 12, 31),
            filed_at=datetime(2025, 2, 1, tzinfo=UTC),
            filing_reference="accn-earlier",
            items={"net_income": Decimal(earlier)},
        ),
        _statement(
            "stmt-later",
            period_end=date(2025, 12, 31),
            filed_at=datetime(2026, 2, 1, tzinfo=UTC),
            filing_reference="accn-later",
            items={"net_income": Decimal(later)},
        ),
    ]
    flags, flagged = rule_val_015_detect_mis_scaling(statements)
    assert flags == []
    assert flagged == set()


def test_val015_unsigned_multiplier_and_amendment_dedupe() -> None:
    """1000x unsigned jumps flag; amendment beside original is one observation."""
    earlier = _statement(
        "stmt-scale-earlier",
        period_end=date(2024, 12, 31),
        filed_at=datetime(2025, 2, 1, tzinfo=UTC),
        filing_reference="accn-scale-earlier",
        items={"revenue": Decimal("100000")},
    )
    later = _statement(
        "stmt-scale-later",
        period_end=date(2025, 12, 31),
        filed_at=datetime(2026, 2, 1, tzinfo=UTC),
        filing_reference="accn-scale-later",
        items={"revenue": Decimal("100000000")},
    )
    flags, flagged = rule_val_015_detect_mis_scaling([earlier, later])
    assert [flag.code for flag in flags] == ["SUSPECTED_SCALE_ERROR"]
    assert flagged == {"stmt-scale-later"}

    amendment = _statement(
        "stmt-scale-amendment",
        filing_type="10-K/A",
        period_end=date(2025, 12, 31),
        filed_at=datetime(2026, 3, 1, tzinfo=UTC),
        filing_reference="accn-scale-amendment",
        items={"revenue": Decimal("100000")},
    )
    flags, flagged = rule_val_015_detect_mis_scaling([earlier, later, amendment])
    assert flags == []
    assert flagged == set()


@pytest.mark.parametrize(
    "item",
    ["short_term_debt", "capital_expenditure", "dividends_paid", "depreciation_and_amortisation"],
)
def test_new_unsigned_items_flag_negative_without_abs(item: str) -> None:
    """AUD-040 four omitted unsigned items now flag negative reported values."""
    assert item in UNSIGNED_LINE_ITEM_SEMANTICS
    statement = _statement("stmt-unsigned", items={item: Decimal("-1")})
    flags = rule_val_007_non_negative_unsigned_items(statement)
    assert [flag.code for flag in flags] == ["NEGATIVE_UNSIGNED_LINE_ITEM"]
    assert statement.items[item] == Decimal("-1")


@pytest.mark.parametrize(
    "item",
    [
        "gross_profit",
        "operating_income",
        "net_income",
        "pre_tax_income",
        "income_tax_expense",
        "interest_expense",
        "operating_cash_flow",
        "shareholders_equity",
        "retained_earnings",
    ],
)
def test_signed_items_are_not_unsigned(item: str) -> None:
    """Signed profit/tax/interest/cash-flow/equity lines may legitimately be negative."""
    assert item not in UNSIGNED_LINE_ITEM_SEMANTICS
    statement = _statement("stmt-signed", items={item: Decimal("-1")})
    assert rule_val_007_non_negative_unsigned_items(statement) == []


def test_every_canonical_item_has_documented_sign_semantics() -> None:
    """AUD-040: unsigned + signed maps partition the canonical item set."""
    unsigned = set(UNSIGNED_LINE_ITEM_SEMANTICS)
    signed = set(SIGNED_LINE_ITEM_SEMANTICS)
    assert unsigned.isdisjoint(signed)
    assert unsigned | signed == set(XBRL_CONCEPT_MAP)
    for semantics in (UNSIGNED_LINE_ITEM_SEMANTICS, SIGNED_LINE_ITEM_SEMANTICS):
        assert all(text.strip() for text in semantics.values())
