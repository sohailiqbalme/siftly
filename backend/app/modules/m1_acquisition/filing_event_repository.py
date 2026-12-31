"""Persistence for OBS-001 filing-event evidence (M1-owned tables).

Checks are append-only: each ingestion inserts one new check row plus
its event rows, and reads return the latest check. A database that has
not run migration 0008 yet is tolerated (pre-migration pattern from
T1): storing is skipped and reads report ``not_available`` instead of
crashing ingestion or inventing a clean result.
"""

import uuid
from datetime import UTC, datetime
from typing import cast

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.contracts.filing_events import (
    FilingEvent,
    FilingEventCheck,
    FilingEventCheckStatus,
    FilingEventKind,
)
from app.modules.m1_acquisition.domain.filing_events import OBSERVATION_ID, SOURCE
from app.modules.m1_acquisition.models import FilingEventCheckRow, FilingEventRow

_COMPANIES = sa.table("companies", sa.column("id", sa.String))


def _ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# AUD-048f: cache the positive inspect result — but only for the
# session (unit of work), never process-wide. A permanent cache goes
# stale when migration 0008 is downgraded under a running process
# (AUD-040 lesson; the downgrade integration test proves it), while
# store+read in one ingestion share a session and inspect once.
# A negative result is never cached either: a database migrated
# after process start must be seen on the next call.
_TABLES_EXIST_INFO_KEY = "filing_event_tables_exist"


def filing_event_tables_exist(db: Session) -> bool:
    """True when migration 0008 has created both filing-event tables."""
    if db.info.get(_TABLES_EXIST_INFO_KEY):
        return True
    bind = db.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    exists = {"filing_event_checks", "filing_events"} <= existing
    if exists:
        db.info[_TABLES_EXIST_INFO_KEY] = True
    return exists


def company_exists(db: Session, company_id: str) -> bool:
    """True when a canonical company row exists (no M2 import from M1)."""
    return (
        db.execute(sa.select(_COMPANIES.c.id).where(_COMPANIES.c.id == company_id)).first()
        is not None
    )


def store_filing_event_check(db: Session, check: FilingEventCheck) -> FilingEventCheck | None:
    """Insert one check + its events; None when the tables do not exist yet.

    The caller owns the transaction (ingestion commits once). The
    returned check carries the stored check id.
    """
    if not filing_event_tables_exist(db):
        return None
    check_id = str(uuid.uuid4())
    db.add(
        FilingEventCheckRow(
            id=check_id,
            company_id=check.company_id,
            observation_id=check.observation_id,
            observation_version=check.observation_version,
            status=check.status,
            checked_from=check.checked_from,
            checked_to=check.checked_to,
            checked_at=check.checked_at,
            source=check.source,
        )
    )
    for event in check.events:
        db.add(
            FilingEventRow(
                id=str(uuid.uuid4()),
                check_id=check_id,
                company_id=event.company_id,
                kind=event.kind,
                form=event.form,
                item=event.item,
                filing_date=event.filing_date,
                report_date=event.report_date,
                accession_number=event.accession_number,
                filing_url=event.filing_url,
                source=event.source,
            )
        )
    db.flush()
    return check.model_copy(update={"check_id": check_id})


def latest_filing_event_check(
    db: Session, company_id: str, *, observation_version: str
) -> FilingEventCheck:
    """Latest stored check for a company, or honest ``not_available``.

    ``not_available`` covers both "never checked" and "migration 0008
    not applied yet" — neither may read as "none found".
    """
    not_available = FilingEventCheck(
        company_id=company_id,
        observation_id=OBSERVATION_ID,
        observation_version=observation_version,
        status="not_available",
        source=SOURCE,
        events=[],
    )
    if not filing_event_tables_exist(db):
        return not_available
    row = db.execute(
        sa.select(FilingEventCheckRow)
        .where(FilingEventCheckRow.company_id == company_id)
        .order_by(FilingEventCheckRow.created_at.desc(), FilingEventCheckRow.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if row is None:
        return not_available
    event_rows = (
        db.execute(
            sa.select(FilingEventRow)
            .where(FilingEventRow.check_id == row.id)
            .order_by(
                FilingEventRow.filing_date.desc(),
                FilingEventRow.accession_number.desc(),
                FilingEventRow.kind.desc(),
            )
        )
        .scalars()
        .all()
    )
    return FilingEventCheck(
        check_id=row.id,
        company_id=row.company_id,
        observation_id=row.observation_id,
        observation_version=row.observation_version,
        status=cast(FilingEventCheckStatus, row.status),
        checked_from=row.checked_from,
        checked_to=row.checked_to,
        checked_at=_ensure_utc(row.checked_at),
        source=row.source,
        events=[
            FilingEvent(
                event_id=f"{event_row.accession_number}:{event_row.kind}",
                company_id=event_row.company_id,
                kind=cast(FilingEventKind, event_row.kind),
                form=event_row.form,
                item=event_row.item,
                filing_date=event_row.filing_date,
                report_date=event_row.report_date,
                accession_number=event_row.accession_number,
                filing_url=event_row.filing_url,
                source=event_row.source,
            )
            for event_row in event_rows
        ],
    )
