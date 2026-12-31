"""M1 acquisition HTTP request and response Pydantic schemas."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.canonical import Company, DataQualityReport, FinancialStatement, Instrument
from app.contracts.filing_events import FilingEventCheck


class CompanySearchResponse(BaseModel):
    """Search result list using canonical Company contracts (FR-1).

    ``degraded`` is True when the company directory or the local
    store could not be checked (or only a stale cached directory
    could be searched): ``companies`` may then be incomplete and
    ``notice``/``notice_ur`` say what is missing, in English and
    Urdu, with retry guidance. ``state`` is the explicit honest
    outcome: ``complete`` / ``no_match`` (searched everywhere) or
    ``degraded`` / ``degraded_no_match`` (partial search; an empty
    degraded result never means "no such company"). When nothing at
    all could be searched the endpoint returns the standard bilingual
    503 error instead of a false empty list.
    """

    companies: list[Company]
    degraded: bool = False
    notice: str | None = None
    notice_ur: str | None = None
    state: Literal["complete", "no_match", "degraded", "degraded_no_match"] = "complete"


class CandidateListResponse(BaseModel):
    """Proposed O2 candidate companies from config/companies.yaml (ADR-0010)."""

    status: str
    prototype_test_set: list[str]
    sectors: dict[str, list[str]]


class IngestionRequest(BaseModel):
    """Trigger idempotent filing + price ingestion for a company (FR-2, FR-3).

    Market name/currency are optional only for the US market (first
    version defaults); a non-US market must state them plus its
    exchange explicitly or the request is a 422 — USD is never assumed
    for another market. The exchange MIC is never defaulted for any
    market (no US -> XNAS/NASDAQ assumption): state exchange_mic (or a
    recognizable exchange_name), or it is resolved from SEC
    submissions directory data / a previously stored instrument; when
    it cannot be resolved, statements still ingest, no price bars are
    stored, and the data-quality report carries an
    EXCHANGE_MIC_UNRESOLVED flag.
    """

    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(min_length=1, max_length=32)
    cik: str | None = Field(default=None, min_length=1, max_length=16)
    market_code: str = Field(default="US", min_length=2, max_length=16, pattern=r"^[A-Za-z]{2,16}$")
    market_name: str | None = Field(default=None, min_length=1, max_length=120)
    currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    exchange_mic: str | None = Field(default=None, min_length=1, max_length=16)
    exchange_name: str | None = Field(default=None, min_length=1, max_length=160)


class IngestionResponse(BaseModel):
    """Summary of one idempotent ingestion run and its DataQualityReport (FR-3).

    ``instrument`` is null when the listing exchange MIC could not be
    resolved (statements ingested, no price bars stored).
    """

    company: Company
    instrument: Instrument | None
    statements_ingested: int
    statements_skipped_duplicate: int
    price_bars_ingested: int
    price_bars_skipped_duplicate: int
    data_quality: DataQualityReport
    filing_events: FilingEventCheck | None = None


class CompanyStatementsResponse(BaseModel):
    """Stored canonical financial statements for a company."""

    company_id: str
    statements: list[FinancialStatement]


class LatestPriceResponse(BaseModel):
    """Latest validated price bar's as-of labelling for a company.

    The raw close is deliberately NOT returned: free-tier licences are
    non-display, so the endpoint exposes only provenance (provider,
    currency, exchange, adjustment basis, retrieval time) and staleness
    for UI as-of labelling. The endpoint 404s with the standard error
    shape when no validated bar is stored — never sample data.
    """

    company_id: str
    ticker: str | None
    trade_date: date
    provider: str
    currency: str
    exchange_mic: str | None
    market_code: str | None
    adjustment: str | None
    retrieved_at: datetime | None
    staleness_days: int = Field(ge=0)
    is_stale: bool
    staleness_label: Literal["fresh", "stale"]
