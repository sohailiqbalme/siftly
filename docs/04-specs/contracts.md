---
id: DOC-CONTRACTS
title: Shared Contracts Catalogue
version: 1.0
status: approved
owner: team
last_updated: 2026-12-06
---

# Shared Contracts Catalogue

All cross-module data shapes live strictly in `backend/app/contracts/` (SSOT). No module may copy these models. Every contract uses Pydantic v2 `ConfigDict(strict=True, frozen=True)`, rejects Python/JSON `float` on monetary/ratio fields (`StrictDecimal`), rejects naive datetimes (`UtcDatetime`), forbids `Any`, and carries `contract_version = "1.0.0"`.

| Contract File | Models / Ports | Purpose | Status |
|---|---|---|---|
| [value_types.py](../../backend/app/contracts/value_types.py) | `StrictDecimal`, `UtcDatetime`, `STRICT_FROZEN_CONFIG` | Enforce Decimal-only money/ratios and UTC-aware timestamps | Finalized |
| [evidence.py](../../backend/app/contracts/evidence.py) | `OutputLabel`, `Evidence`, `AnalysisSnapshot` | Provenance record and immutable snapshot (FR-9). `OutputLabel` implements FR-9's 4 required output classes (`provider_retrieved`, `system_calculated`, `rule_produced`, `llm_generated`). | Finalized (D0) |
| [canonical.py](../../backend/app/contracts/canonical.py) | `Market`, `Exchange`, `Company`, `Instrument`, `FinancialStatement`, `PriceBar`, `QualityFlag`, `DataQualityReport`, `MarketDataSource` | Universal market-independent canonical entities and replaceable price adapter port shape (FR-2, FR-3) | Finalized (D0, D2) |
| [metrics.py](../../backend/app/contracts/metrics.py) | `MetricStatus`, `MetricResult` | Deterministic metric output supporting `computed`, `not_applicable`, and `insufficient_data` with fail-closed validation (FR-4) | Finalized (D0) |
| [risk.py](../../backend/app/contracts/risk.py) | `FindingLabel`, `RiskFinding` | Deterministic risk rule / divergence output with threshold version and evidence (FR-5, FR-6) | Finalized (D0) |
| [peers.py](../../backend/app/contracts/peers.py) | `PeerValue`, `PeerMetricComparison`, `PeerComparison` | Peer median & range comparison only; no ranking or best-company fields (FR-7, FR-8) | Finalized (D0) |
| [assistant.py](../../backend/app/contracts/assistant.py) | `ClaimCheckResult`, `VerifiedExplanation` | Claim verification result and verified/fallback assistant output (FR-11, FR-12) | Finalized (D0) |
| [auth.py](../../backend/app/contracts/auth.py) | `Role`, `LanguagePreference`, `User`, `SessionToken`, `AuditLogEvent` | User accounts, session metadata, and audit events (FR-19) | Finalized (M11) |
