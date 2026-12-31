"""Link audit: bounded retries, provider interval, PSX no-fetch, report."""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[3]
SEC_URL = "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/doc.htm"


def _audit_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "audit_evidence_links", REPO_ROOT / "scripts/audit_evidence_links.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_offline_validation_and_invalid() -> None:
    module = _audit_module()
    results = module.audit_links([{"url": SEC_URL}, {"url": "http://www.sec.gov/x?token=1"}])
    assert [r["label"] for r in results] == ["valid_offline", "invalid"]


def test_live_retries_bounded_and_psx_never_fetched() -> None:
    module = _audit_module()
    calls: list[str] = []

    def flaky(url: str, locator: str) -> tuple[int | None, str | None, bool | None]:
        calls.append(url)
        return (503, None, None) if len(calls) < 3 else (200, url, True)

    results = module.audit_links(
        [
            {"url": SEC_URL, "accession": "0000320193-24-000123", "locator": "Item 8"},
            {"url": "https://www.psx.com.pk/market-summary"},
        ],
        fetcher=flaky,
        retries=2,
        min_interval_seconds=0,
        sleep=lambda _: None,
    )
    assert results[0]["label"] == "ok"
    assert results[0]["detail"] == "attempts=3"
    assert results[1]["label"] == "not_fetched_no_authorization"
    assert all("psx.com.pk" not in call for call in calls)


def test_access_restricted_not_retried_or_bypassed() -> None:
    module = _audit_module()
    calls = 0

    def restricted(url: str, locator: str) -> tuple[int, str, None]:
        nonlocal calls
        calls += 1
        return 403, url, None

    results = module.audit_links([{"url": SEC_URL}], fetcher=restricted, sleep=lambda _: None)
    assert results[0]["label"] == "access_restricted"
    assert calls == 1


def test_dated_report() -> None:
    module = _audit_module()
    report = module.render_report(
        [{"url": SEC_URL, "label": "broken", "detail": "attempts=1"}],
        live=True,
        when=datetime(2026, 12, 31, tzinfo=UTC),
    )
    assert report.startswith("# Evidence link audit — 2026-12-31")
    assert "1 needing attention" in report
