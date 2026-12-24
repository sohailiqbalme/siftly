"""OBS-001 filing-event detection tests (synthetic, test-only).

All payloads below are synthetic and unverified against a real filing;
they model the SEC submissions feed field shapes only (form,
filingDate, reportDate, accessionNumber, items, primaryDocument).
"""

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.contracts.filing_events import FilingEvent, FilingEventCheck
from app.modules.m1_acquisition.domain.filing_events import (
    FilingEventConfig,
    detect_filing_events,
    load_filing_event_config,
)

CHECKED_AT = datetime(2026, 12, 13, tzinfo=UTC)
CONFIG = FilingEventConfig(
    version="test",
    late_notice_forms=("NT 10-K", "NT 10-K/A", "NT 10-Q", "NT 10-Q/A"),
    item_forms=("8-K", "8-K/A"),
    items=("4.01", "4.02"),
    lookback_days=None,
)


def _payload(rows: list[dict[str, str]]) -> dict[str, object]:
    """Synthetic submissions payload from row dicts (test-only)."""
    keys = ("form", "filingDate", "reportDate", "accessionNumber", "items", "primaryDocument")
    return {
        "filings": {
            "recent": {key: [row.get(key, "") for row in rows] for key in keys},
        }
    }


def _detect(payload: dict[str, object], config: FilingEventConfig = CONFIG) -> FilingEventCheck:
    return detect_filing_events(
        payload,
        company_id="sec:0000000001",
        cik="0000000001",
        config=config,
        checked_at=CHECKED_AT,
    )


def test_detects_nt_and_8k_items_with_dates_and_links() -> None:
    """NT 10-K, NT 10-Q, 8-K 4.01 and 8-K 4.02 become dated linked events."""
    check = _detect(
        _payload(
            [
                {
                    "form": "8-K",
                    "filingDate": "2026-11-02",
                    "reportDate": "2026-10-30",
                    "accessionNumber": "0000000001-26-000040",
                    "items": "4.02,9.01",
                    "primaryDocument": "synthetic-8k.htm",
                },
                {
                    "form": "NT 10-Q",
                    "filingDate": "2026-08-14",
                    "reportDate": "2026-06-30",
                    "accessionNumber": "0000000001-26-000030",
                    "primaryDocument": "synthetic-nt.htm",
                },
                {
                    "form": "8-K",
                    "filingDate": "2026-05-01",
                    "reportDate": "2026-04-28",
                    "accessionNumber": "0000000001-26-000020",
                    "items": "2.02,4.01",
                    "primaryDocument": "synthetic-auditor.htm",
                },
                {
                    "form": "NT 10-K",
                    "filingDate": "2025-03-03",
                    "reportDate": "2024-12-31",
                    "accessionNumber": "0000000001-25-000010",
                    "primaryDocument": "synthetic-ntk.htm",
                },
                {
                    "form": "10-K",
                    "filingDate": "2025-03-20",
                    "reportDate": "2024-12-31",
                    "accessionNumber": "0000000001-25-000011",
                    "primaryDocument": "synthetic-10k.htm",
                },
            ]
        )
    )
    assert check.status == "events_found"
    assert check.checked_from == date(2025, 3, 3)
    assert check.checked_to == date(2026, 11, 2)
    assert [(e.kind, e.form, e.item, e.filing_date) for e in check.events] == [
        ("non_reliance_restatement", "8-K", "4.02", date(2026, 11, 2)),
        ("late_filing_notice", "NT 10-Q", None, date(2026, 8, 14)),
        ("auditor_change", "8-K", "4.01", date(2026, 5, 1)),
        ("late_filing_notice", "NT 10-K", None, date(2025, 3, 3)),
    ]
    assert check.events[0].filing_url == (
        "https://www.sec.gov/Archives/edgar/data/1/000000000126000040/synthetic-8k.htm"
    )
    assert check.events[0].report_date == date(2026, 10, 30)


def test_none_found_carries_checked_range_never_clean_claim() -> None:
    """No candidates -> none_found with the exact range checked."""
    check = _detect(
        _payload(
            [
                {
                    "form": "10-K",
                    "filingDate": "2026-02-20",
                    "accessionNumber": "0000000001-26-000001",
                },
                {
                    "form": "8-K",
                    "filingDate": "2026-06-01",
                    "accessionNumber": "0000000001-26-000002",
                    "items": "2.02,9.01",
                },
            ]
        )
    )
    assert check.status == "none_found"
    assert check.events == []
    assert check.checked_from == date(2026, 2, 20)
    assert check.checked_to == date(2026, 6, 1)
    assert check.checked_at == CHECKED_AT


def test_both_items_on_one_8k_make_two_events_and_duplicates_dedup() -> None:
    """One 8-K with 4.01+4.02 is two events; a repeated row dedups."""
    row = {
        "form": "8-K/A",
        "filingDate": "2026-01-15",
        "accessionNumber": "0000000001-26-000005",
        "items": "4.01, 4.02",
        "primaryDocument": "",
    }
    check = _detect(_payload([row, dict(row)]))
    assert check.status == "events_found"
    assert sorted(e.kind for e in check.events) == [
        "auditor_change",
        "non_reliance_restatement",
    ]
    # No primary document in the feed: link to the filing index page.
    assert check.events[0].filing_url.endswith("/0000000001-26-000005-index.html")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"filings": {}},
        {"filings": {"recent": {}}},
        {"filings": {"recent": {"form": [], "filingDate": [], "accessionNumber": []}}},
        # Misaligned parallel arrays cannot be trusted.
        {
            "filings": {
                "recent": {
                    "form": ["NT 10-K", "10-K"],
                    "filingDate": ["2026-01-01"],
                    "accessionNumber": ["0000000001-26-000001", "0000000001-26-000002"],
                }
            }
        },
        # Unparseable filing date: the checked range would be a guess.
        {
            "filings": {
                "recent": {
                    "form": ["10-K"],
                    "filingDate": ["not-a-date"],
                    "accessionNumber": ["0000000001-26-000001"],
                }
            }
        },
        # Candidate event with a malformed accession cannot be linked.
        {
            "filings": {
                "recent": {
                    "form": ["NT 10-K"],
                    "filingDate": ["2026-01-01"],
                    "accessionNumber": ["bogus"],
                }
            }
        },
        # Non-string items field is not a feed shape we can read.
        {
            "filings": {
                "recent": {
                    "form": ["8-K"],
                    "filingDate": ["2026-01-01"],
                    "accessionNumber": ["0000000001-26-000001"],
                    "items": [4.01],
                }
            }
        },
    ],
)
def test_missing_or_malformed_feed_fails_closed_not_available(
    payload: dict[str, object],
) -> None:
    """Missing/malformed data is not_available, never none_found."""
    check = _detect(payload)
    assert check.status == "not_available"
    assert check.events == []
    assert check.checked_from is None
    assert check.checked_to is None


def test_lookback_window_limits_rows_and_range() -> None:
    """A config lookback window (when set) bounds both events and range."""
    config = FilingEventConfig(
        version="test",
        late_notice_forms=CONFIG.late_notice_forms,
        item_forms=CONFIG.item_forms,
        items=CONFIG.items,
        lookback_days=365,
    )
    check = _detect(
        _payload(
            [
                {
                    "form": "NT 10-K",
                    "filingDate": "2020-01-01",
                    "accessionNumber": "0000000001-20-000001",
                },
                {
                    "form": "10-K",
                    "filingDate": "2026-02-20",
                    "accessionNumber": "0000000001-26-000001",
                },
            ]
        ),
        config,
    )
    assert check.status == "none_found"
    assert check.checked_from == date(2026, 2, 20)


def test_shipped_config_loads_with_internal_d102_decision() -> None:
    """config/risk_rules.yaml OBS-001: D102 internal, 365-day lookback."""
    config = load_filing_event_config()
    assert config.items == ("4.01", "4.02")
    assert "NT 10-K" in config.late_notice_forms
    assert "NT 10-Q" in config.late_notice_forms
    assert config.lookback_days == 365
    assert config.version == "1.0.0-internal"


def test_contract_rejects_dishonest_shapes() -> None:
    """none_found without a range, and non-SEC links, cannot be built."""
    with pytest.raises(ValidationError):
        FilingEventCheck(
            company_id="sec:0000000001",
            observation_id="OBS-001",
            observation_version="test",
            status="none_found",
            source="SEC_EDGAR",
            events=[],
        )
    with pytest.raises(ValidationError):
        FilingEvent(
            event_id="x",
            company_id="sec:0000000001",
            kind="auditor_change",
            form="8-K",
            item="4.02",
            filing_date=date(2026, 1, 1),
            accession_number="0000000001-26-000001",
            filing_url="https://example.com/filing.htm",
            source="SEC_EDGAR",
        )
