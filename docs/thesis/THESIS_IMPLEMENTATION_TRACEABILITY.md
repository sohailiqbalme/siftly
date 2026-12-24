# Thesis–Implementation Traceability

Maps thesis claims to implementation evidence. Status vocabulary:
VERIFIED (local), PARTIALLY_VERIFIED, BLOCKED_EXTERNAL,
PENDING_HUMAN_REVIEW, NOT_APPLICABLE. "Local" = uncommitted RM tree,
SQLite/fake providers — never upgraded to production claims.

| Thesis area | Requirement | Implementation evidence | Status |
|---|---|---|---|
| Objectives O1 | Requirements/lit review/architecture/DB | SRS, charter, ADRs, design docs | VERIFIED (docs); sync pending |
| O2 ingestion 30/5 sectors | FR-2/FR-3 | EDGAR adapter; candidate list proposed; PSX pending permission | PARTIALLY_VERIFIED / BLOCKED_EXTERNAL (PSX) |
| O3 metrics | FR-4, 26 metrics v1.1.0 | Golden 10/10 independent calc; edge matrix | VERIFIED local; golden acceptance PENDING_HUMAN_REVIEW (owner) |
| O4 risk rules | FR-5/FR-6, 8 rules + OBS-001 | Rule suites; D102/D103 decided, activation pending | PARTIALLY_VERIFIED |
| O5 peers | FR-7/FR-8 | Eligibility/median tests, min_peers=3 | VERIFIED local |
| O6 evidence/report | FR-9/FR-10 | Snapshots, evidence view; peer provenance limits | PARTIALLY_VERIFIED |
| O7 assistant | FR-11–FR-14 | Benchmark 62/62 auto, 0 unsupported; C03/C06/C08 unsigned | PARTIALLY_VERIFIED / PENDING_HUMAN_REVIEW |
| O8 interface | FR-15–FR-20 | Web E2E (mocked API) 11; mobile jsdom 111; native/voice/RTL-browser unverified | PARTIALLY_VERIFIED |
| O9 evaluation | NFR-1–10 | Coverage/latency/security local; user study + baseline not run; Postgres/Docker blocked in VM | PARTIALLY_VERIFIED / BLOCKED_EXTERNAL |
| FR-21 docs section | Formula catalogue in-app | formulas.md + UI docs | VERIFIED local |
| FR-22 API-first | Versioned module APIs | OpenAPI generated; drift unverified until commit | PARTIALLY_VERIFIED |
| FR-23 security | Threat model, auth | Security suites; TLS D62, read-gating D54 open | PARTIALLY_VERIFIED |
| FR-24 reliability | Error shape, backup/rollback | Error tests; backup/staging D63 unverified | PARTIALLY_VERIFIED |
| FR-25–FR-30 | Enhancements | Design/proposal only (OBS-001 precursor) | NOT_APPLICABLE to current build claims |
| RS-1 | Scope B research | Not started | NOT_APPLICABLE to FYP |
