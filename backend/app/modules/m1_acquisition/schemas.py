"""M1 acquisition HTTP request and response Pydantic schemas."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.canonical import Company, DataQualityReport, FinancialStatement, Instrument


class CompanySearchResponse(BaseModel):
    """Search result list using canonical Company contracts (FR-1)."""

    companies: list[Company]


class CandidateListResponse(BaseModel):
    """Proposed O2 candidate companies from config/companies.yaml (ADR-0010)."""

    status: str
    prototype_test_set: list[str]
    sectors: dict[str, list[str]]


class IngestionRequest(BaseModel):
    """Trigger idempotent filing + price ingestion for a company (FR-2, FR-3)."""

    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(min_length=1, max_length=32)
    cik: str | None = Field(default=None, min_length=1, max_length=16)
    market_code: str = Field(default="US", min_length=1, max_length=16)
    market_name: str = Field(default="United States", min_length=1, max_length=120)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    exchange_mic: str = Field(default="XNAS", min_length=1, max_length=16)
    exchange_name: str = Field(default="NASDAQ", min_length=1, max_length=160)


class IngestionResponse(BaseModel):
    """Summary of one idempotent ingestion run and its DataQualityReport (FR-3)."""

    company: Company
    instrument: Instrument
    statements_ingested: int
    statements_skipped_duplicate: int
    price_bars_ingested: int
    price_bars_skipped_duplicate: int
    data_quality: DataQualityReport


class CompanyStatementsResponse(BaseModel):
    """Stored canonical financial statements for a company."""

    company_id: str
    statements: list[FinancialStatement]


class LatestPriceResponse(BaseModel):
    """Latest stored close for a company, with source and as-of date.

    ``close`` is a Decimal-safe string. The endpoint 404s with the standard
    error shape when no real bar is stored — never sample data.
    """

    company_id: str
    ticker: str | None
    close: str
    trade_date: date
    provider: str
    currency: str
