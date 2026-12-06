"""DRAFT: Universal market-independent canonical contracts (FR-3, M2).

Needs team approval before Step 1 database schema generation.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class Market(BaseModel):
    """A country or regional market (e.g. US, PSX), independent of data provider."""

    code: str = Field(description="ISO/market identifier, e.g. US, PK.")
    name: str
    currency: str = Field(description="Primary reporting/trading currency ISO code.")


class Exchange(BaseModel):
    """A stock exchange within a market."""

    mic: str = Field(description="ISO 10383 Market Identifier Code.")
    name: str
    market_code: str


class Company(BaseModel):
    """Canonical listed company entity, market-independent."""

    company_id: str
    name: str
    sector: str
    market_code: str
    fiscal_year_end_month: int = Field(ge=1, le=12)
    external_ids: dict[str, str] = Field(
        default_factory=dict,
        description="Provider-specific IDs, e.g. {'sec_cik': '0000320193'}.",
    )


class Instrument(BaseModel):
    """Tradable equity instrument for a canonical company."""

    instrument_id: str
    company_id: str
    ticker: str
    exchange_mic: str
    currency: str


class FinancialStatement(BaseModel):
    """Normalized periodic financial statement line items (income, balance sheet, cash flow)."""

    company_id: str
    period_end: date
    period_type: Literal["annual", "quarterly"]
    currency: str
    provider: str
    filing_reference: str
    filed_at: datetime
    items: dict[str, Decimal] = Field(default_factory=dict)


class PriceBar(BaseModel):
    """Normalized market price observation for an instrument."""

    instrument_id: str
    trade_date: date
    currency: str
    close: Decimal
    provider: str


class QualityFlag(BaseModel):
    """Validation issue or data-quality warning raised by M2 (FR-3)."""

    code: str
    severity: Literal["warning", "error"]
    field: str
    reason: str


class DataQualityReport(BaseModel):
    """Data-quality and availability summary attached to an analysis (FR-3)."""

    company_id: str
    passed: bool
    flags: list[QualityFlag] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    stale_inputs: list[str] = Field(default_factory=list)
