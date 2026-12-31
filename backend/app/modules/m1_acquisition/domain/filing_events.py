"""OBS-001 filing-event detection from SEC submissions feed fields only.

Deterministic and feed-only: form, filingDate, reportDate,
accessionNumber, items and primaryDocument. No filing body is read, no
free text is interpreted, and no LLM is involved. Anything malformed
fails closed to ``not_available`` — a feed that cannot be read honestly
must never read as "none found". D102 was decided internally
(2026-12-24): a 365-day lookback in config, neutral wording only — an
event is dated filing evidence, never labelled distress or fraud. It is
not a risk rule, carries no score, and is not advice.
"""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from app.contracts.filing_events import FilingEvent, FilingEventCheck, FilingEventKind
from app.core.config import load_domain_config
from app.core.evidence_links import build_sec_filing_link

OBSERVATION_ID = "OBS-001"
SOURCE = "SEC_EDGAR"

_ACCESSION_PATTERN = re.compile(r"^\d{10}-\d{2}-\d{6}$")

_ITEM_KINDS: dict[str, FilingEventKind] = {
    "4.01": "auditor_change",
    "4.02": "non_reliance_restatement",
}


@dataclass(frozen=True)
class FilingEventConfig:
    """OBS-001 settings from config/risk_rules.yaml (thresholds in config)."""

    version: str
    late_notice_forms: tuple[str, ...]
    item_forms: tuple[str, ...]
    items: tuple[str, ...]
    lookback_days: int | None


def _string_tuple(raw: object, *, key: str) -> tuple[str, ...]:
    if (
        not isinstance(raw, list)
        or not raw
        or not all(isinstance(v, str) and v.strip() for v in raw)
    ):
        raise ValueError(f"filing_event_observation.{key} must be a non-empty list of strings")
    return tuple(v.strip().upper() for v in raw if isinstance(v, str))


def load_filing_event_config() -> FilingEventConfig:
    """Load and validate the OBS-001 config section; raise on any bad value."""
    cfg = load_domain_config("risk_rules.yaml")
    section = cfg.get("filing_event_observation")
    if not isinstance(section, dict):
        raise ValueError("risk_rules.yaml must carry a filing_event_observation section")
    if section.get("id") != OBSERVATION_ID:
        raise ValueError(f"filing_event_observation.id must be {OBSERVATION_ID}")
    version = section.get("version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("filing_event_observation.version must be a non-empty string")
    items_raw = section.get("items")
    if not isinstance(items_raw, list) or not items_raw:
        raise ValueError("filing_event_observation.items must be a non-empty list")
    items = tuple(str(v).strip() for v in items_raw)
    unknown = [item for item in items if item not in _ITEM_KINDS]
    if unknown:
        raise ValueError(f"filing_event_observation.items has unknown item(s): {unknown}")
    lookback = section.get("lookback_days")
    if lookback is not None and (
        isinstance(lookback, bool) or not isinstance(lookback, int) or lookback < 1
    ):
        raise ValueError("filing_event_observation.lookback_days must be null or a positive int")
    return FilingEventConfig(
        version=version.strip(),
        late_notice_forms=_string_tuple(section.get("late_notice_forms"), key="late_notice_forms"),
        item_forms=_string_tuple(section.get("item_forms"), key="item_forms"),
        items=items,
        lookback_days=lookback,
    )


def _not_available(
    *, company_id: str, version: str, checked_at: datetime | None
) -> FilingEventCheck:
    return FilingEventCheck(
        company_id=company_id,
        observation_id=OBSERVATION_ID,
        observation_version=version,
        status="not_available",
        checked_at=checked_at,
        source=SOURCE,
        events=[],
    )


def _parse_feed_date(raw: object) -> date | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


def _filing_url(*, cik: str, accession: str, primary_document: object) -> str:
    """SEC Archives link via the shared deterministic link builder.

    Callers only reach here with a pattern-valid accession; a builder
    refusal (malformed CIK) still yields the index URL shape the
    contract validator accepts, never a guessed document link.
    """
    link = build_sec_filing_link(cik=cik, accession=accession, primary_document=primary_document)
    if link is not None:
        return link.url
    cik_int = cik.strip().lstrip("0") or "0"
    accession_nodash = accession.replace("-", "")
    return (
        f"https://www.sec.gov/Archives/edgar/data/{cik_int}/"
        f"{accession_nodash}/{accession}-index.html"
    )


@dataclass(frozen=True)
class _FeedRow:
    form: str
    filing_date: date
    report_date: date | None
    accession: str
    items: tuple[str, ...]
    primary_document: object


def _parse_rows(recent: dict[str, object]) -> list[_FeedRow] | None:
    """Parse the parallel feed arrays; None when alignment cannot be trusted."""
    arrays: dict[str, list[object]] = {}
    for key in ("form", "filingDate", "accessionNumber", "reportDate", "items", "primaryDocument"):
        raw = recent.get(key)
        if raw is None and key in ("reportDate", "items", "primaryDocument"):
            continue
        if not isinstance(raw, list):
            return None
        arrays[key] = raw
    lengths = {len(values) for values in arrays.values()}
    if len(lengths) != 1:
        return None
    rows: list[_FeedRow] = []
    for index in range(len(arrays["form"])):
        form_raw = arrays["form"][index]
        accession_raw = arrays["accessionNumber"][index]
        filing_date = _parse_feed_date(arrays["filingDate"][index])
        if not isinstance(form_raw, str) or not form_raw.strip():
            return None
        if not isinstance(accession_raw, str) or not accession_raw.strip():
            return None
        if filing_date is None:
            return None
        items_value: object = arrays["items"][index] if "items" in arrays else ""
        if items_value is None:
            items_value = ""
        # OBS-001 scope retained (only configured 4.01/4.02 items ever
        # match), but the feed shape is accepted both ways SEC has been
        # observed to emit it: a comma string ("4.01,4.02") or a list of
        # strings (["4.01", "4.02"]). Anything else fails closed.
        if isinstance(items_value, list):
            if not all(isinstance(token, str) for token in items_value):
                return None
            items = tuple(token.strip() for token in items_value if token.strip())
        elif isinstance(items_value, str):
            items = tuple(token.strip() for token in items_value.split(",") if token.strip())
        else:
            return None
        rows.append(
            _FeedRow(
                form=" ".join(form_raw.strip().upper().split()),
                filing_date=filing_date,
                report_date=_parse_feed_date(arrays["reportDate"][index])
                if "reportDate" in arrays
                else None,
                accession=accession_raw.strip(),
                items=items,
                primary_document=arrays["primaryDocument"][index]
                if "primaryDocument" in arrays
                else None,
            )
        )
    return rows


def detect_filing_events(
    submissions_payload: dict[str, object],
    *,
    company_id: str,
    cik: str,
    config: FilingEventConfig,
    checked_at: datetime | None = None,
) -> FilingEventCheck:
    """Check one submissions feed for OBS-001 events (pure, feed fields only).

    The checked range is the earliest-to-latest filing date of the feed
    rows actually read (after the config lookback window when one is
    set), so "none found" always names the data it covers. An empty,
    missing or malformed feed is ``not_available``, never ``none_found``.
    """
    moment = checked_at if checked_at is not None else datetime.now(UTC)
    filings = submissions_payload.get("filings")
    recent = filings.get("recent") if isinstance(filings, dict) else None
    if not isinstance(recent, dict):
        return _not_available(company_id=company_id, version=config.version, checked_at=moment)
    rows = _parse_rows(recent)
    if not rows:
        return _not_available(company_id=company_id, version=config.version, checked_at=moment)
    if config.lookback_days is not None:
        earliest = moment.date() - timedelta(days=config.lookback_days)
        rows = [row for row in rows if row.filing_date >= earliest]
        if not rows:
            return _not_available(company_id=company_id, version=config.version, checked_at=moment)

    events: list[FilingEvent] = []
    seen: set[tuple[str, str]] = set()
    for row in rows:
        kinds: list[tuple[FilingEventKind, str | None]] = []
        if row.form in config.late_notice_forms:
            kinds.append(("late_filing_notice", None))
        if row.form in config.item_forms:
            for config_item in config.items:
                if config_item in row.items:
                    kinds.append((_ITEM_KINDS[config_item], config_item))
        if not kinds:
            continue
        if not _ACCESSION_PATTERN.fullmatch(row.accession):
            # A candidate event whose filing cannot be linked honestly:
            # fail the whole check closed rather than drop it silently.
            return _not_available(company_id=company_id, version=config.version, checked_at=moment)
        for kind, item in kinds:
            dedup_key = (row.accession, kind)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            events.append(
                FilingEvent(
                    event_id=f"{row.accession}:{kind}",
                    company_id=company_id,
                    kind=kind,
                    form=row.form,
                    item=item,
                    filing_date=row.filing_date,
                    report_date=row.report_date,
                    accession_number=row.accession,
                    filing_url=_filing_url(
                        cik=cik, accession=row.accession, primary_document=row.primary_document
                    ),
                    source=SOURCE,
                )
            )
    events.sort(key=lambda e: (e.filing_date, e.accession_number, e.kind), reverse=True)
    return FilingEventCheck(
        company_id=company_id,
        observation_id=OBSERVATION_ID,
        observation_version=config.version,
        status="events_found" if events else "none_found",
        checked_from=min(row.filing_date for row in rows),
        checked_to=max(row.filing_date for row in rows),
        checked_at=moment,
        source=SOURCE,
        events=events,
    )
