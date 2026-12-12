"""SEC EDGAR HTTP adapter (data.sec.gov + www.sec.gov) with User-Agent, rate limit, and retries."""

import json
import threading
import time
from collections.abc import Callable
from functools import lru_cache

import httpx

from app.core.config import load_domain_config, settings
from app.core.http_client import build_http_client, get_with_retry
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError

SEC_DIRECTORY_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL_TEMPLATE = "https://data.sec.gov/submissions/CIK{cik10}.json"
SEC_SUBMISSIONS_ARCHIVE_URL_TEMPLATE = "https://data.sec.gov/submissions/{file_name}"
SEC_COMPANY_FACTS_URL_TEMPLATE = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"
MAX_SEC_REQUESTS_PER_SECOND = 10
_MIN_ANNUAL_FILINGS_IN_RECENT = 5
_MAX_SUBMISSION_ARCHIVE_FILES = 5

# A sub-nanosecond pacing remainder is float noise, not a real wait:
# no clock (real or fake) can advance past it, so the re-check below
# treats it as due instead of spinning on a sleep too small to move
# the clock. 1ns is far below the 100ms pacing interval (10 req/s).
_PACE_EPSILON_SECONDS = 1e-9


@lru_cache(maxsize=1)
def load_sec_rate_limit_rps() -> int:
    """Return configured SEC EDGAR limit capped at the verified 10 req/s ceiling (NFR-8).

    Loaded once per process; call ``load_sec_rate_limit_rps.cache_clear()`` in
    tests that change the underlying config before constructing a client.
    """
    cfg = load_domain_config("rate_limits.yaml")
    sec_cfg = cfg.get("sec_edgar", {})
    raw = sec_cfg.get("requests_per_second", settings.sec_rate_limit_per_second)
    configured = int(raw) if isinstance(raw, int) and raw > 0 else MAX_SEC_REQUESTS_PER_SECOND
    return min(configured, MAX_SEC_REQUESTS_PER_SECOND)


class SecEdgarClient:
    """Rate-limited, retrying SEC EDGAR API adapter (FR-2, NFR-8, FR-24.3)."""

    def __init__(
        self,
        *,
        user_agent: str | None = None,
        requests_per_second: int | None = None,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        resolved_ua = (user_agent if user_agent is not None else settings.sec_user_agent).strip()
        if not resolved_ua:
            raise ValueError("SEC EDGAR User-Agent must be configured (contact details required).")
        self.user_agent = resolved_ua
        rps = (
            min(requests_per_second, MAX_SEC_REQUESTS_PER_SECOND)
            if requests_per_second is not None and requests_per_second > 0
            else load_sec_rate_limit_rps()
        )
        self.requests_per_second = rps
        self._min_interval = 1.0 / float(rps)
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._lock = threading.Lock()
        self._last_request_at: float | None = None
        self._owns_client = http_client is None
        self._client = (
            http_client
            if http_client is not None
            else build_http_client(
                headers={"User-Agent": self.user_agent, "Accept": "application/json"}
            )
        )

    def close(self) -> None:
        """Close the underlying httpx client if owned by this adapter."""
        if self._owns_client:
            self._client.close()

    def _pace_request(self) -> None:
        """Ensure consecutive SEC EDGAR calls stay below requests_per_second.

        The lock is held only to read/update the last-request timestamp: it
        is released while sleeping, and the timestamp is re-checked after
        waking, so a request made by another thread during the sleep is
        honoured instead of being overwritten.

        The loop also exits when the clock has not advanced across a sleep:
        if time is not passing (a frozen or stopped clock, or a sleep that
        returned without the clock moving), sleeping again would wait the
        same interval forever, so the request proceeds instead of spinning
        unboundedly. A real clock that did advance — even by less than the
        interval, e.g. a sleep that returned early — keeps the re-check.
        """
        while True:
            with self._lock:
                now = self._clock()
                if self._last_request_at is None:
                    self._last_request_at = now
                    return
                remaining = self._min_interval - (now - self._last_request_at)
                if remaining <= _PACE_EPSILON_SECONDS:
                    self._last_request_at = now
                    return
            self._sleep(remaining)
            if self._clock() <= now:
                # The clock did not advance across the sleep: another sleep
                # of the same length would wait the same interval again.
                # Record this request at the current time and proceed.
                with self._lock:
                    self._last_request_at = self._clock()
                return

    def _fetch_json(self, url: str) -> dict[str, object]:
        self._pace_request()
        try:
            response = get_with_retry(self._client, url)
        except httpx.HTTPError as exc:
            raise AcquisitionDomainError("provider_unavailable", 503) from exc

        if response.status_code == 404:
            raise AcquisitionDomainError("not_found", 404)
        if response.status_code >= 400:
            raise AcquisitionDomainError("provider_unavailable", 503)

        try:
            payload = response.json()
        except (json.JSONDecodeError, ValueError) as exc:
            raise AcquisitionDomainError("acquisition_failed", 502) from exc

        if not isinstance(payload, dict):
            raise AcquisitionDomainError("acquisition_failed", 502)
        return dict(payload)

    def fetch_company_directory(self) -> dict[str, object]:
        """Fetch SEC EDGAR company_tickers.json mapping."""
        return self._fetch_json(SEC_DIRECTORY_URL)

    def fetch_submissions(self, cik: str) -> dict[str, object]:
        """Fetch SEC EDGAR filing history and metadata for a 10-digit CIK.

        High-frequency filers (e.g. major banks issuing structured notes) push
        older 10-K/10-Q filings out of `filings.recent` (1,000-entry window)
        into `filings.files`. When `recent` holds fewer than
        `_MIN_ANNUAL_FILINGS_IN_RECENT` 10-K filings, pull up to
        `_MAX_SUBMISSION_ARCHIVE_FILES` archived chunks and merge their filing
        arrays into a shallow copy of `recent` so multi-year fundamentals
        remain available.
        """
        cik10 = cik.strip().zfill(10)
        payload = self._fetch_json(SEC_SUBMISSIONS_URL_TEMPLATE.format(cik10=cik10))
        filings = payload.get("filings")
        if not isinstance(filings, dict):
            return payload
        recent = filings.get("recent")
        archive_files = filings.get("files")
        if not isinstance(recent, dict) or not isinstance(archive_files, list):
            return payload

        forms = recent.get("form")
        if not isinstance(forms, list):
            return payload
        annual_count = sum(1 for form in forms if str(form).strip() == "10-K")
        if annual_count >= _MIN_ANNUAL_FILINGS_IN_RECENT or not archive_files:
            return payload

        merged_recent: dict[str, object] = {
            key: list(value) if isinstance(value, list) else value for key, value in recent.items()
        }
        merge_keys = (
            "form",
            "filingDate",
            "reportDate",
            "accessionNumber",
            "items",
            "primaryDocument",
        )
        fetched = 0
        for file_entry in archive_files:
            if (
                fetched >= _MAX_SUBMISSION_ARCHIVE_FILES
                or annual_count >= _MIN_ANNUAL_FILINGS_IN_RECENT
            ):
                break
            if not isinstance(file_entry, dict):
                continue
            file_name = str(file_entry.get("name", "")).strip()
            if not file_name:
                continue
            archive_payload = self._fetch_json(
                SEC_SUBMISSIONS_ARCHIVE_URL_TEMPLATE.format(file_name=file_name)
            )
            fetched += 1
            arch_forms = archive_payload.get("form")
            if isinstance(arch_forms, list):
                annual_count += sum(1 for form in arch_forms if str(form).strip() == "10-K")
            for key in merge_keys:
                target_list = merged_recent.get(key)
                extra = archive_payload.get(key)
                if isinstance(target_list, list) and isinstance(extra, list):
                    target_list.extend(extra)

        return {**payload, "filings": {**filings, "recent": merged_recent}}

    def fetch_company_facts(self, cik: str) -> dict[str, object]:
        """Fetch SEC EDGAR XBRL companyfacts payload for a 10-digit CIK."""
        cik10 = cik.strip().zfill(10)
        return self._fetch_json(SEC_COMPANY_FACTS_URL_TEMPLATE.format(cik10=cik10))
