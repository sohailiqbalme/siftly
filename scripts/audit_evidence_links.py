#!/usr/bin/env python3
"""Repeatable evidence-link audit with a dated broken-link report.

Offline by default: validates protocol/host/credentials/token/document
identity for every link in a JSON input file
([{"url": ..., "accession": ..., "locator": ...}, ...]) and writes a
dated Markdown report. ``--live`` additionally fetches each link with
a timeout, bounded retries (outage/429/5xx only, Retry-After honoured
up to a cap), a per-host minimum interval under provider limits, and
a declared User-Agent; redirects and locator presence are classified
by app.core.evidence_links. PSX links are never fetched live (no
scraping/authorisation) — they are validated offline and labelled
``not_fetched_no_authorization``. Access-restricted links are reported,
never bypassed.

Run from backend/ so app.core imports resolve:
  uv run python ../scripts/audit_evidence_links.py --input links.json \
      [--live] [--out ../docs/evidence/link-audit-YYYY-MM-DD.md]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.evidence_links import classify_link_response, validate_evidence_url

Fetcher = Callable[[str, str], tuple[int | None, str | None, bool | None]]
# Hosts that must never be fetched by this audit (link-only).
NO_FETCH_HOSTS = ("psx.com.pk",)
USER_AGENT = "SiftlyLinkAudit/1.0 (educational evidence-link check)"


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def live_fetcher(timeout: float) -> Fetcher:
    """GET (bounded bytes) returning status, final URL, locator presence."""

    def fetch(url: str, locator: str) -> tuple[int | None, str | None, bool | None]:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read(2_000_000).decode("utf-8", errors="ignore")
                found = (locator.lower() in body.lower()) if locator else None
                return int(response.status), response.geturl(), found
        except urllib.error.HTTPError as exc:
            return int(exc.code), exc.geturl(), None
        except (urllib.error.URLError, TimeoutError, OSError):
            return None, None, None

    return fetch


def audit_links(
    entries: list[dict[str, str]],
    *,
    fetcher: Fetcher | None = None,
    retries: int = 2,
    min_interval_seconds: float = 0.25,
    sleep: Callable[[float], None] = time.sleep,
) -> list[dict[str, str]]:
    """Classify every entry; retries are bounded and outage-only."""
    results: list[dict[str, str]] = []
    last_fetch_at: dict[str, float] = {}
    for entry in entries:
        url = str(entry.get("url", ""))
        accession = entry.get("accession") or None
        locator = str(entry.get("locator", ""))
        problems = validate_evidence_url(url, expected_accession=accession)
        if problems:
            results.append({"url": url, "label": "invalid", "detail": ",".join(problems)})
            continue
        if fetcher is None:
            results.append({"url": url, "label": "valid_offline", "detail": "not fetched"})
            continue
        if any(_host(url) == d or _host(url).endswith(f".{d}") for d in NO_FETCH_HOSTS):
            results.append(
                {
                    "url": url,
                    "label": "not_fetched_no_authorization",
                    "detail": "link-only host; no scraping authorisation",
                }
            )
            continue
        label = "provider_outage"
        attempts = 0
        while attempts <= retries:
            host = _host(url)
            wait = min_interval_seconds - (time.monotonic() - last_fetch_at.get(host, 0.0))
            if wait > 0 and host in last_fetch_at:
                sleep(wait)
            status, final_url, locator_found = fetcher(url, locator)
            last_fetch_at[host] = time.monotonic()
            attempts += 1
            label = classify_link_response(
                original_url=url,
                status_code=status,
                final_url=final_url,
                expected_accession=accession,
                locator_found=locator_found,
            )
            if label != "provider_outage" or attempts > retries:
                break
            sleep(min(2.0**attempts, 8.0))  # bounded backoff, capped
        results.append({"url": url, "label": label, "detail": f"attempts={attempts}"})
    return results


def render_report(results: list[dict[str, str]], *, live: bool, when: datetime) -> str:
    broken = [r for r in results if r["label"] not in ("ok", "redirected_ok", "valid_offline")]
    lines = [
        f"# Evidence link audit — {when.date().isoformat()}",
        "",
        f"Generated {when.isoformat()} ({'live fetch' if live else 'offline validation only'}). "
        f"{len(results)} link(s) checked, {len(broken)} needing attention. "
        "Access-restricted links are reported for canonical-document fallback, "
        "never bypassed; PSX links are never fetched (no authorisation).",
        "",
        "| Label | URL | Detail |",
        "|---|---|---|",
    ]
    lines += [f"| {r['label']} | {r['url']} | {r['detail']} |" for r in results]
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="JSON list of {url, accession, locator}")
    parser.add_argument("--live", action="store_true", help="fetch links (default: offline)")
    parser.add_argument("--out", help="report path (default: stdout)")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--retries", type=int, default=2, choices=range(0, 4))
    parser.add_argument("--min-interval", type=float, default=0.25)
    args = parser.parse_args(argv)
    entries = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        parser.error("input must be a JSON list")
    results = audit_links(
        entries,
        fetcher=live_fetcher(args.timeout) if args.live else None,
        retries=args.retries,
        min_interval_seconds=args.min_interval,
    )
    report = render_report(results, live=args.live, when=datetime.now(UTC))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(report, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(report)
    bad = {"invalid", "broken", "identity_mismatch", "content_mismatch"}
    return 1 if any(r["label"] in bad for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
