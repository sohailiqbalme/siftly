# Spec: Contracts and Canonical Model (Step 1 — M2)
Objective: O2 (and shared foundation for O3–O7)   Module: M2   Status: approved (D0–D2 approved by Sohail 2026-12-06)

## Purpose
Finalize the shared Pydantic v2 contracts (`backend/app/contracts/`), implement the
market-independent canonical SQLAlchemy 2.x data model (`backend/app/modules/m2_validation/`),
create the `0002_m2_canonical_model` Alembic migration extending `0001_m11_accounts`, and
define the `MarketDataSource` adapter port shape (FR-2, FR-3, FR-9).

## Justification for `OutputLabel` (FR-9)
`OutputLabel = Literal["provider_retrieved", "system_calculated", "rule_produced", "llm_generated"]`
is required directly by **FR-9** in `docs/01-requirements/srs.md` (and SRS Table 3.1):
> "The system shall record provenance for every significant value and finding...; shall label each
> output as a provider-retrieved value, a system-calculated value, a rule-produced finding or
> LLM-generated text; and shall store each completed analysis as an immutable snapshot..."

`docs/04-specs/evidence.md` (§Rules) carries the identical 4-label requirement. Without
`OutputLabel` on `Evidence`, downstream modules (M3, M4, M6, M7, M8) and the UI (M9) cannot
distinguish provider inputs from calculated metrics, rule outputs, or LLM-generated text.

## Alignment with SRS Fig 3.6 & Fig 3.7
- **Important note:** Binary Office files (including Fig 3.6 class diagram and Fig 3.7 ERD inside
  the SRS Word file, Google Drive file ID `15OKkJGtAsU7qRi57VGucTQ4caPXgLFOz`) are not stored
  in Git and are not present on this local machine.
- Entity names and field lists implemented here match `docs/01-requirements/srs.md`,
  `docs/04-specs/evidence.md`, `docs/03-design/database.md`, and the approved §5 entity model
  (`Company`, `FinancialStatement`, `PriceBar`, `MetricResult`, `RiskFinding`, `PeerComparison`,
  `AnalysisSnapshot`, `EvidenceRecord`, plus `Market`, `Exchange`, `Instrument` required by FR-3).
- **Human verification flag:** Visual field-by-field comparison against Fig 3.6 and Fig 3.7 in the
  Google Drive SRS Word file must be confirmed by the team before Step 3 builds on these tables.

## Scope

### In scope
1. **Contracts (`backend/app/contracts/` — D0 approved):**
   - `value_types.py` — shared strict `StrictDecimal` (no `float`) and `UtcDatetime` (no naive `datetime`).
   - `evidence.py` — `OutputLabel`, `Evidence`, `AnalysisSnapshot` (immutable).
   - `canonical.py` — `Market`, `Exchange`, `Company`, `Instrument`, `FinancialStatement`, `PriceBar` (`open`, `high`, `low`, `close`, `volume`), `QualityFlag`, `DataQualityReport`, `MarketDataSource` port (D2).
   - `metrics.py` — `MetricStatus`, `MetricResult` (supports `computed`, `not_applicable`, `insufficient_data` with explicit reason).
   - `risk.py` — `FindingLabel`, `RiskFinding`.
   - `peers.py` — `PeerValue`, `PeerMetricComparison`, `PeerComparison` (median & range only, no ranking).
   - `assistant.py` — `ClaimCheckResult`, `VerifiedExplanation`.
   - `auth.py` — finalized in M11 (`User`, `SessionToken`, `AuditLogEvent`); verified untouched.
2. **Canonical ORM Models (`backend/app/modules/m2_validation/models/`):**
   - One model file per entity group (`market.py`, `company.py`, `financial_statement.py`, `price_bar.py`, `analysis_snapshot.py`, `evidence_record.py`, `metric_result.py`, `risk_finding.py`, `peer_comparison.py`), re-exported via `models/__init__.py` (`models.py` replaced by `models/` package so every entity group has its own file while keeping the vertical-slice `models` import path intact).
   - Immutability guard: SQLAlchemy `before_update` listener blocking in-place updates on `AnalysisSnapshotRow` and `MetricResultRow`.
3. **Alembic Migration (`backend/alembic/versions/0002_m2_canonical_model.py`):**
   - Chains after `0001_m11_accounts` (never edits `0001`), with full `upgrade()` and `downgrade()`.
4. **Price Adapter Port (`MarketDataSource` — D2 approved):**
   - Interface shape only (`provider_name`, `licence_tier_note`, `fetch_daily_prices`, `health_check`). No provider chosen or fetched.
5. **Contract, Schema, Migration, Immutability & Decimal/UTC Tests.**

### Out of scope (do not build in Step 1)
- SEC EDGAR ingestion (Step 3 / M1), price provider selection or fetching, validation engine rules (Step 4 / M2), metric formulas (Step 5 / M3), risk rules (Step 6 / M4), peer engine (Step 7 / M5), report builder (Step 8 / M6), verifier/assistant (Steps 9–10 / M7–M8), UI (Step 11 / M9), evaluation (Step 12 / M10), LLM calls, or real-company seed data.

## Standards & Type Rules (§4, D1 approved)
- **Pydantic v2 strict:** `ConfigDict(strict=True, frozen=True)` on all contracts; zero `Any`; every contract carries `contract_version: str = "1.0.0"`.
- **Money & Ratios = `Decimal` only (D1):** Python/JSON `float` rejected on all monetary/ratio fields.
  - Monetary amounts (`open`, `high`, `low`, `close`, statement amounts): `NUMERIC(20, 4)`.
  - Ratios / calculated metrics / peer median & range: `NUMERIC(20, 6)`.
  - `volume`: non-negative integer (`BIGINT` in SQL, `int >= 0` in Pydantic).
- **Timestamps = UTC timezone-aware only (D1):** Naive `datetime` (`tzinfo is None`) rejected in Pydantic; DB uses `DateTime(timezone=True)` and normalizes UTC.
- **No fabricated data:** Tests use clearly synthetic values (e.g. ticker `"TEST"`, company `"Test Synthetic Corp"`), never real-company filings.

## Approved Decisions (D0–D2)
- **D0:** All 6 contracts (`evidence.py`, `canonical.py`, `metrics.py`, `risk.py`, `peers.py`, `assistant.py`) approved to finalize (`DRAFT` removed); `auth.py` verified unchanged from M11.
- **D1:** `NUMERIC(20, 4)` for money, `NUMERIC(20, 6)` for ratios/metrics, `Decimal` only (no `float`), and timezone-aware UTC for all timestamps.
- **D2:** `MarketDataSource` Protocol in `backend/app/contracts/canonical.py` (re-exported by `m2_validation/api.py` and `m2_validation/adapters/market_data_source.py`); primary provider remains `TBD` (`ADR-0007`).

## Acceptance Criteria (GIVEN / WHEN / THEN)
- **FR-9 / Evidence & Immutability:**
  - GIVEN an `Evidence` or `AnalysisSnapshot` contract WHEN serialized to JSON (`model_dump_json`) and parsed back (`model_validate_json`) THEN all fields round-trip losslessly with UTC timezone preserved; mutating fields raises `ValidationError`.
  - GIVEN a persisted `AnalysisSnapshotRow` or `MetricResultRow` WHEN an in-place SQLAlchemy `UPDATE` is attempted THEN `ImmutabilityError` (`ValueError`) is raised before SQL execution.
- **FR-3 / Canonical Model & Strict Types:**
  - GIVEN a `PriceBar` or `FinancialStatement` constructed with a Python/JSON `float` monetary amount or naive `datetime` WHEN validated THEN Pydantic raises `ValidationError`.
  - GIVEN companies across multiple markets, sectors, and fiscal year-end months (`1`..`12`) WHEN stored via M2 ORM models THEN all foreign keys, unique constraints, and `Decimal`/`UTC` columns persist and query cleanly.
- **FR-4 / "Not Applicable" Metric Handling:**
  - GIVEN a `MetricResult` with `status="not_applicable"` and a non-empty `reason` WHEN validated THEN `value` must be `None`; GIVEN `status="computed"` with `value=None` THEN validation fails.
- **FR-8 / Peer Comparison Shape:**
  - GIVEN `PeerMetricComparison` and `PeerComparison` WHEN inspected THEN only median/range/difference fields exist and no `rank` or `best_company` field exists.
- **FR-2 / MarketDataSource & Migrations:**
  - GIVEN a fresh database WHEN `upgrade head` → `downgrade 0001_m11_accounts` → `upgrade head` executes THEN all Step 1 tables are created, cleanly dropped, and recreated while M11 tables (`0001_m11_accounts`) remain untouched.

## Open questions (`TODO(supervisor)`)
- Primary licensed price provider (`ADR-0007`), LLM provider/model/cost (`ADR-0006`), and 30-company candidate list (`ADR-0010`) remain `TBD`.
- Visual field-list cross-check against binary Fig 3.6 and Fig 3.7 in the Google Drive SRS Word file (`15OKkJGtAsU7qRi57VGucTQ4caPXgLFOz`).
