# Spec: Company Search and Data Acquisition (Step 3 — M1)
Objective: O2   Module: M1   Status: proposed (Sohail review at end of Step 3)

## Purpose
Allow a user or downstream module to search and select a company by name or ticker (FR-1),
retrieve financial filings from SEC EDGAR and market prices through the replaceable
`MarketDataSource` adapter (FR-2), store normalized canonical records idempotently in the
Step 1 tables, and produce a `DataQualityReport` for every ingestion (FR-3).

## Scope

### In scope
1. **Company search (FR-1):** Search by name or ticker using the EDGAR company directory
   (CIK lookup) and/or locally persisted canonical `companies` + `instruments`, returning
   canonical `Company` contracts.
2. **SEC EDGAR adapter (FR-2, NFR-8):** Official `data.sec.gov` submissions & XBRL
   company-facts client + `www.sec.gov/files/company_tickers.json` directory lookup.
   - Sends declared `User-Agent` from `settings.sec_user_agent`.
   - Enforces verified SEC EDGAR rate limit of **≤ 10 requests per second** (NFR-8, verified
     from `sec.gov` EDGAR APIs guidance; configured in `config/rate_limits.yaml`).
   - Uses explicit timeouts, bounded retries with pause, and fails closed on errors (FR-24.3).
3. **Price adapter (FR-2, ADR-0007):** Implements the finalized `MarketDataSource` Protocol
   from `backend/app/contracts/canonical.py` via a clearly-labelled **`FakeMarketDataSource`**
   test/local adapter. Primary licensed price provider remains `TBD`. Yahoo Finance is
   explicitly rejected and never used.
4. **Idempotent canonical ingestion (FR-2, FR-3):** Persists `markets`, `exchanges`,
   `companies`, `instruments`, `financial_statements`, and `price_bars` using `Decimal`
   (never `float`) and UTC-aware timestamps. Re-running the same filing/period/provider
   creates zero duplicate rows. The listing exchange MIC is never defaulted for any
   market (no US → XNAS/NASDAQ): it is stated explicitly, resolved from SEC
   submissions directory data (`tickers`/`exchanges`), or resolved from a previously
   stored instrument; when unresolved, statements still ingest, no instrument or
   price bars are stored, and the report carries `EXCHANGE_MIC_UNRESOLVED`.
5. **Data-quality report (FR-3):** Every ingestion emits a `DataQualityReport` listing
   missing, stale, or inconsistent inputs via `QualityFlag` records (stores what arrived,
   flags issues, never guesses values).
6. **30-company / 5-sector candidate config (O2, ADR-0010):** Stored in
   `config/companies.yaml` and explicitly marked `proposed` (awaiting approval).
7. **M1 public API & HTTP endpoints (FR-22):** `m1_acquisition/api.py` and `/api/v1/acquisition/*`
   routes, plus OpenAPI + shared TypeScript type regeneration.

### Out of scope (do not build in Step 3)
- Validation rules engine beyond ingestion flags (Step 4 / M2), metric calculations
  (Step 5 / M3), risk rules (Step 6 / M4), peer comparisons (Step 7 / M5), reports/snapshots
  (Step 8 / M6), LLM verifier/assistant (Steps 9–10 / M7–M8), web/mobile UI screens
  (Step 11 / M9), evaluation suite (Step 12 / M10), real price provider integration (TBD),
  or any LLM call.

## Decisions Recorded (D0–D3)
- **D0 (Filings source):** SEC EDGAR (`data.sec.gov`, official, free, no API key).
- **D1 (Price adapter):** `FakeMarketDataSource` behind `MarketDataSource`; primary provider
  remains `TBD` (`ADR-0007`). Swapping a real provider later touches only the adapter.
- **D2 (30-company list):** Proposed candidate set in `config/companies.yaml` (`status: proposed`,
  `ADR-0010`); ingestion works for any company and supports a small prototype test set first.
- **D3 (SEC rate limit):** Verified from `sec.gov` as **10 requests per second** per IP with
  declared `User-Agent` (`AppName ContactEmail@domain.com`), stored in `config/rate_limits.yaml`.

## Acceptance Criteria (GIVEN / WHEN / THEN)

- **FR-1 / Company Search:**
  - GIVEN an EDGAR directory fixture containing companies across multiple sectors WHEN
    `search_companies(query)` or `GET /api/v1/acquisition/companies/search?q=...` is called
    with a partial name or ticker THEN matching canonical `Company` records are returned.
  - GIVEN the directory provider fails (timeout, 5xx, or a malformed payload that
    parses to zero usable entries) WHEN search is called THEN it degrades honestly
    (FR-24): a stale cached directory is served if one exists, else locally stored
    matches are returned, each with `degraded: true` and a bilingual (EN/UR) notice
    with retry guidance. Only when nothing could be searched and nothing was found
    does search return the standard bilingual 503 `provider_unavailable` error — an
    empty result list always means "searched, no match", never a false empty.
- **FR-2 / EDGAR & Price Adapters:**
  - GIVEN a recorded/synthetic EDGAR submissions + XBRL company-facts response WHEN
    `SecEdgarClient` fetches a company's filings THEN it sends the declared `User-Agent`,
    paces requests within the `10 req/s` limit, parses `10-K`/`10-Q`/`8-K` periods into
    `Decimal` items and UTC `filed_at`, and fails closed with `AcquisitionDomainError` after
    bounded retries on HTTP 5xx/timeout.
  - GIVEN `FakeMarketDataSource` implementing `MarketDataSource` WHEN daily bars are
    requested THEN `Decimal` `PriceBar` records are returned without network calls or Yahoo.
- **FR-3 / Idempotency, Multi-Sector, Fiscal Year-Ends & Data Quality:**
  - GIVEN the same filing and price bars ingested twice WHEN `ingest_company` runs a second
    time THEN the database row counts in `companies`, `instruments`, `financial_statements`,
    and `price_bars` remain unchanged (zero duplicates).
  - GIVEN companies with differing fiscal year-ends (e.g., Sep, Jun, Jan, Dec) or
    sector-specific blank line items (e.g., a bank with no inventory/COGS) WHEN ingested THEN
    each statement retains its filing `period_end` and `fiscal_year_end_month`, stores
    available values as-is, and reports missing/stale/inconsistent inputs in `DataQualityReport`.
- **FR-22 / Public API:**
  - GIVEN M1 routes mounted under `/api/v1/acquisition/` WHEN `make openapi types` runs THEN
    all endpoints expose typed Pydantic schemas and `ErrorResponse` on failures.

## Open questions (`TODO(supervisor)`)
- Primary licensed price provider (`ADR-0007`), approval/swap of the 30-company list in
  `config/companies.yaml` (`ADR-0010`), and Step 1 visual check of SRS Fig 3.6/3.7 (`A1`).
