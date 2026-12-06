# Plan: Company Search and Data Acquisition (Step 3 — M1)

## Approach
Implement M1 (`backend/app/modules/m1_acquisition/`) as a strict vertical slice that
communicates with the rest of the system solely through `contracts/` and `api.py` (never
importing `m2_validation`, keeping `import-linter` direction `m2 -> m1` intact).

## Files and modules touched
- `config/companies.yaml`: proposed 30-company / 5-sector candidate list (`status: proposed`).
- `backend/app/core/errors.py`: bilingual `provider_unavailable` and `acquisition_failed` codes.
- `backend/app/modules/m1_acquisition/`:
  - `adapters/sec_edgar_client.py`: `SecEdgarClient` (`httpx` + `User-Agent` + ≤10 req/s limiter + retries/timeouts).
  - `adapters/fake_market_data_source.py`: `FakeMarketDataSource` implementing `MarketDataSource`.
  - `domain/edgar_parser.py`: pure parser from SEC JSON/XBRL into `Company`, `Instrument`, `FinancialStatement`, `QualityFlag`.
  - `domain/data_quality.py`: pure `evaluate_ingestion_quality` producing `DataQualityReport`.
  - `domain/acquisition_service.py`: search, ingestion orchestration, and candidate config loader.
  - `repository.py`: idempotent SQLAlchemy Core persistence into Step 1 canonical tables (`markets`, `exchanges`, `companies`, `instruments`, `financial_statements`, `price_bars`).
  - `schemas.py`: HTTP request/response schemas.
  - `api.py`: public Python door (`AcquisitionDomainError`, `search_companies`, `ingest_company`, `list_candidate_companies`, `get_edgar_client`, `get_market_data_source`).
  - `router.py`: `/api/v1/acquisition/*` endpoints.
- `backend/app/main.py`: mount `m1_acquisition.router` and `AcquisitionDomainError` handler.
- `backend/tests/`: synthetic recorded EDGAR fixtures + unit, integration, and architecture tests.
- `docs/`: `04-specs/data-sources.md`, `03-design/database.md`, `03-design/api.md`, `01-requirements/rtm.md`, `STATUS.md`, `CHANGELOG.md`.

## Data and persistence
- Uses Step 1 canonical tables (`0002_m2_canonical_model`, untouched) via SQLAlchemy Core table reflection (`autoload_with=bind`) so M1 avoids duplicating ORM definitions and never imports `m2_validation`.
- Monetary items stored as stringified exact `Decimal`s in `financial_statements.items` and `NUMERIC(20, 4)` in `price_bars`. All timestamps stored as timezone-aware UTC.

## Errors and edge cases
- Network failures, HTTP 429/5xx after bounded retries, or malformed JSON raise `AcquisitionDomainError("provider_unavailable", 503)` cleanly (no raw exceptions or stack traces).
- Missing company / CIK raises `AcquisitionDomainError("not_found", 404)`.
- Missing XBRL tags or stale filings never crash ingestion; they emit explicit `QualityFlag` warnings/errors in `DataQualityReport`.

## Test strategy
- **Unit (`backend/tests/unit/m1_acquisition/`):** EDGAR parser, `Decimal` conversion (no floats), rate-limit pacing, retry/timeout fail-closed behavior via `httpx.MockTransport`, `FakeMarketDataSource`, data-quality flags (missing/stale/inconsistent).
- **Integration (`backend/tests/integration/test_m1_acquisition_flow.py`):** Alembic `0001`+`0002` migrated DB, search endpoint, full ingestion, idempotent re-run (zero duplicates), multi-sector & differing fiscal year-ends (Sep/Jun/Jan/Dec + financial firm).
- Zero live internet calls in any test.

## Risks
- Live `data.sec.gov` schemas vary across older XBRL filers; parser uses resilient US-GAAP/IFRS tag fallbacks and flags missing tags in `DataQualityReport` rather than guessing.
