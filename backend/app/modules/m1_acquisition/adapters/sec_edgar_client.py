"""SEC EDGAR HTTP adapter (data.sec.gov + www.sec.gov) with User-Agent, rate limit, and retries.

Transport is the shared ``ProviderHttpClient`` (AUD-026): paced at or
below the SEC 10 req/s ceiling, bounded retries with Retry-After,
explicit timeout, and a hard response-body cap from
``config/providers.yaml`` (``sec_edgar.max_response_bytes``). Bodies are
decoded with ``parse_float=Decimal`` so XBRL values never pass through
binary float. Every fetch records provenance (URL, status, byte count,
SHA-256, retrieval time) on the client; archive submission chunks are
isolated per chunk — one bad chunk never discards the filings already
read, and truncation at the configured chunk cap is recorded, never
silent.
"""

import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from functools import lru_cache

import httpx

from app.core.config import load_domain_config, settings
from app.core.security_guards import validate_outbound_url
from app.modules.m1_acquisition.adapters.provider_http import ProviderHttpClient
from app.modules.m1_acquisition.domain.errors import AcquisitionDomainError, ProviderFetchError

_ALLOWED_HOSTS = frozenset({"www.sec.gov", "data.sec.gov"})  # SSRF pin (P10-009)
SEC_DIRECTORY_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL_TEMPLATE = "https://data.sec.gov/submissions/CIK{cik10}.json"
SEC_SUBMISSIONS_ARCHIVE_URL_TEMPLATE = "https://data.sec.gov/submissions/{file_name}"
SEC_COMPANY_FACTS_URL_TEMPLATE = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"
for _template in (
    SEC_DIRECTORY_URL,
    SEC_SUBMISSIONS_URL_TEMPLATE,
    SEC_SUBMISSIONS_ARCHIVE_URL_TEMPLATE,
    SEC_COMPANY_FACTS_URL_TEMPLATE,
):
    validate_outbound_url(
        _template.replace("{cik10}", "0000000001").replace("{file_name}", "x.json"),
        allowed_hosts=_ALLOWED_HOSTS,
    )
MAX_SEC_REQUESTS_PER_SECOND = 10
_MIN_ANNUAL_FILINGS_IN_RECENT = 5
_DEFAULT_MAX_RESPONSE_BYTES = 64 * 1024 * 1024
_DEFAULT_MAX_ARCHIVE_FILES = 20
_ARCHIVE_FILE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.json$")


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


def _sec_config() -> dict[str, object]:
    """``sec_edgar`` section of config/providers.yaml, or empty when absent."""
    try:
        cfg = load_domain_config("providers.yaml")
    except Exception:
        return {}
    section = cfg.get("sec_edgar")
    return section if isinstance(section, dict) else {}


def _config_int(section: dict[str, object], key: str, default: int, *, minimum: int) -> int:
    raw = section.get(key)
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and raw >= minimum else default


@dataclass(frozen=True)
class SecFetchProvenance:
    """Provenance of one SEC response actually read (never the body)."""

    url: str
    status_code: int
    byte_count: int
    sha256: str
    retrieved_at: datetime


@dataclass(eq=False)
class SecEdgarClient:
    """Rate-limited, retrying, Decimal-safe SEC EDGAR adapter (FR-2, NFR-8, FR-24.3)."""

    user_agent: str | None = None
    requests_per_second: int | None = None
    http_client: httpx.Client | None = None
    sleep_fn: Callable[[float], None] = time.sleep
    clock_fn: Callable[[], float] = time.monotonic
    max_response_bytes: int | None = None
    max_archive_files: int | None = None
    timeout_seconds: float | None = None
    max_retries: int | None = None
    now_fn: Callable[[], datetime] = lambda: datetime.now(UTC)
    provenance_log: list[SecFetchProvenance] = field(default_factory=list)
    archive_failures: list[str] = field(default_factory=list)
    submissions_truncated: bool = False
    _http: ProviderHttpClient = field(init=False, repr=False)

    def __post_init__(self) -> None:
        resolved_ua = (
            self.user_agent if self.user_agent is not None else settings.sec_user_agent
        ).strip()
        if not resolved_ua:
            raise ValueError("SEC EDGAR User-Agent must be configured (contact details required).")
        self.user_agent = resolved_ua
        rps = (
            min(self.requests_per_second, MAX_SEC_REQUESTS_PER_SECOND)
            if self.requests_per_second is not None and self.requests_per_second > 0
            else load_sec_rate_limit_rps()
        )
        self.requests_per_second = rps
        section = _sec_config()
        max_bytes = self.max_response_bytes or _config_int(
            section, "max_response_bytes", _DEFAULT_MAX_RESPONSE_BYTES, minimum=1024
        )
        self.max_archive_files = self.max_archive_files or _config_int(
            section, "max_archive_files", _DEFAULT_MAX_ARCHIVE_FILES, minimum=1
        )
        timeout = self.timeout_seconds
        if timeout is None:
            raw_timeout = section.get("timeout_seconds")
            timeout = (
                float(raw_timeout)
                if isinstance(raw_timeout, (int, float)) and raw_timeout > 0
                else 10.0
            )
        retries = self.max_retries
        if retries is None:
            retries = _config_int(section, "max_retries", 2, minimum=0)
        self._http = ProviderHttpClient(
            "sec_edgar",
            allowed_hosts=_ALLOWED_HOSTS,
            timeout_seconds=timeout,
            max_retries=retries,
            min_interval_seconds=1.0 / float(rps),
            max_response_bytes=max_bytes,
            http_client=self.http_client,
            sleep_fn=self.sleep_fn,
            clock_fn=self.clock_fn,
        )

    def close(self) -> None:
        """Close the underlying httpx client if owned by this adapter."""
        self._http.close()

    @property
    def last_provenance(self) -> SecFetchProvenance | None:
        """Provenance of the most recent SEC response, or None before any fetch."""
        return self.provenance_log[-1] if self.provenance_log else None

    def _fetch_json(self, url: str) -> dict[str, object]:
        try:
            response = self._http.get(
                url,
                headers={"User-Agent": self.user_agent or "", "Accept": "application/json"},
            )
        except ProviderFetchError as exc:
            # Oversized/invalid bodies are a bad payload (502); transport,
            # quota and rate-limit failures are provider-unavailable (503).
            if exc.kind in ("oversized_response", "invalid_response"):
                raise AcquisitionDomainError("acquisition_failed", 502) from None
            raise AcquisitionDomainError("provider_unavailable", 503) from None
        self.provenance_log.append(
            SecFetchProvenance(
                url=url,
                status_code=response.status_code,
                byte_count=len(response.content),
                sha256=hashlib.sha256(response.content).hexdigest(),
                retrieved_at=self.now_fn(),
            )
        )
        if response.status_code == 404:
            raise AcquisitionDomainError("not_found", 404)
        if response.status_code >= 400:
            raise AcquisitionDomainError("provider_unavailable", 503)
        try:
            payload = json.loads(response.content, parse_float=Decimal)
        except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
            raise AcquisitionDomainError("acquisition_failed", 502) from None
        if not isinstance(payload, dict):
            raise AcquisitionDomainError("acquisition_failed", 502)
        return {str(key): value for key, value in payload.items()}

    def fetch_company_directory(self) -> dict[str, object]:
        """Fetch SEC EDGAR company_tickers.json mapping (validated shape)."""
        payload = self._fetch_json(SEC_DIRECTORY_URL)
        if not payload or not all(isinstance(value, dict) for value in payload.values()):
            raise AcquisitionDomainError("acquisition_failed", 502)
        return payload

    def fetch_submissions(self, cik: str) -> dict[str, object]:
        """Fetch SEC EDGAR filing history and metadata for a 10-digit CIK.

        High-frequency filers push older 10-K/10-Q filings out of
        `filings.recent` into `filings.files` archive chunks. When
        `recent` holds fewer than five 10-K filings, archive chunks are
        merged (deduplicated by accession) until enough annual history
        is present, the chunks run out, or the configured cap is hit.
        Each chunk is isolated: a failing/malformed chunk is recorded in
        ``archive_failures`` and skipped, never discarding filings
        already read. Hitting the cap sets ``submissions_truncated``.
        """
        cik10 = cik.strip().zfill(10)
        payload = self._fetch_json(SEC_SUBMISSIONS_URL_TEMPLATE.format(cik10=cik10))
        filings = payload.get("filings")
        if not isinstance(filings, dict):
            # Malformed shape: return as-is; the parser fails closed on it.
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
        recent_accessions = recent.get("accessionNumber")
        seen_accessions = {
            str(value).strip()
            for value in (recent_accessions if isinstance(recent_accessions, list) else [])
            if isinstance(value, str) and value.strip()
        }
        recent_list_keys = [key for key, value in recent.items() if isinstance(value, list)]
        cap = self.max_archive_files or _DEFAULT_MAX_ARCHIVE_FILES
        fetched = 0
        for file_entry in archive_files:
            if annual_count >= _MIN_ANNUAL_FILINGS_IN_RECENT:
                break
            if fetched >= cap:
                self.submissions_truncated = True
                break
            if not isinstance(file_entry, dict):
                continue
            file_name = str(file_entry.get("name", "")).strip()
            if not _ARCHIVE_FILE_PATTERN.fullmatch(file_name) or ".." in file_name:
                self.archive_failures.append(file_name or "<unnamed>")
                continue
            fetched += 1
            try:
                archive_payload = self._fetch_json(
                    SEC_SUBMISSIONS_ARCHIVE_URL_TEMPLATE.format(file_name=file_name)
                )
            except AcquisitionDomainError:
                self.archive_failures.append(file_name)
                continue
            arch_forms = archive_payload.get("form")
            if not isinstance(arch_forms, list):
                self.archive_failures.append(file_name)
                continue
            # Merge only parallel arrays aligned with the chunk's form
            # array. A chunk without aligned accession numbers cannot be
            # deduplicated or linked honestly, so it contributes nothing.
            # Recent list keys absent/misaligned in the chunk are padded
            # with None for accepted rows; otherwise the merged parallel
            # arrays would silently shift against each other.
            aligned = {
                key: value
                for key, value in archive_payload.items()
                if isinstance(value, list) and len(value) == len(arch_forms)
            }
            accessions = aligned.get("accessionNumber")
            if "form" not in aligned or not isinstance(accessions, list):
                self.archive_failures.append(file_name)
                continue
            for index, form in enumerate(arch_forms):
                accession = (
                    str(accessions[index]).strip() if isinstance(accessions[index], str) else ""
                )
                if not accession or not isinstance(form, str) or not form.strip():
                    continue
                if accession in seen_accessions:
                    continue
                seen_accessions.add(accession)
                if form.strip() == "10-K":
                    annual_count += 1
                for key in recent_list_keys:
                    target = merged_recent[key]
                    if isinstance(target, list):
                        extra = aligned.get(key)
                        target.append(extra[index] if isinstance(extra, list) else None)
        return {**payload, "filings": {**filings, "recent": merged_recent}}

    def fetch_company_facts(self, cik: str) -> dict[str, object]:
        """Fetch SEC EDGAR XBRL companyfacts payload for a 10-digit CIK."""
        cik10 = cik.strip().zfill(10)
        payload = self._fetch_json(SEC_COMPANY_FACTS_URL_TEMPLATE.format(cik10=cik10))
        if not isinstance(payload.get("facts"), dict):
            raise AcquisitionDomainError("acquisition_failed", 502)
        return payload
