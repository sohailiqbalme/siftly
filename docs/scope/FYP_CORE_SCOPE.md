# Scope A — Core FYP Product

**Status:** authoritative scope record (Master Prompt v2.0 §2.1, 2026-12-24).
**Baseline:** `main` @ `2600d95` plus the uncommitted RM-02–RM-07 working tree
(preserved; nothing committed, pushed or deployed by this documentation slice).
RM-08 and later milestones are frozen in this slice.

## Objective

A complete, working, production-ready financial analysis and educational
decision-support platform for students and non-expert investors: financial
information that is understandable, verifiable, accessible and traceable.
Educational only — no buy/sell/hold advice, no price prediction, no trading,
no personalised advice (AGENTS.md hard rule 4; FR-13, FR-14).

## In scope

- **Architecture:** modular monolith (M1–M11), market-independent business
  logic, universal provider adapters, configurable financial methodology,
  versioned APIs/contracts, immutable reproducible analysis snapshots.
- **Markets:** United States and Pakistan (PSX) as equal intended product
  requirements. Approved commitment preserved: at least 30 US companies
  across at least five sectors (O2). Equivalent Pakistan functionality is a
  core objective; a 5–10 company PSX set is an initial *validation* stage,
  30 companies across five sectors is the engineering target. Authorized
  data only: annual/quarterly statements, authorized prices, corporate
  actions/disclosures, currency/unit normalization, permission tracking.
  PSX data authorization is **pending, not granted**; a signed university
  endorsement letter does not itself grant PSX permission.
- **Financial analysis:** statement normalization, 26 deterministic metrics
  (`config/metrics.yaml` v1.1.0), trends, profitability/liquidity/solvency/
  leverage/cash-flow/efficiency/growth/valuation/earnings-quality analysis,
  Piotroski F-Score, Altman Z-Score, Sloan accrual ratio, 8 risk rules
  (RULE-001–008) plus OBS-001 filing-event observation, sector applicability,
  peer comparison (median and range only, never ranking), explainable
  evidence-backed reporting.
- **AI:** evidence-grounded question answering and explanations, deterministic
  calculation integration, numerical/period/entity claim verification,
  missing/conflicting evidence handling, false-premise correction, safe
  deterministic fallback, bilingual (English/Urdu) responses. The LLM never
  calculates or invents numbers (AGENTS.md hard rules 1–3).
- **Advanced product features (internally adopted enhancements, not yet
  formally approved academic amendments):** FR-25 dated external events,
  FR-26 issuer exposure mapping, FR-27 what-if scenarios, FR-28 saved
  research/watchlists, FR-29 universal provider conformance, FR-30 local
  demonstration capability; macro indicators (rates, FX, inflation,
  commodity exposure) with a strict documented-exposure vs unsupported-causal
  distinction. Not implemented in RM-02–RM-07; not part of this slice.
- **Applications:** web and mobile with feature parity, English/Urdu with RTL,
  voice, authentication/accounts, research history, saved research, evidence
  exploration, downloadable reports, responsive/accessible UI, reliable
  error handling (FR-15–FR-24).
- **Production readiness:** correct calculations, authorized data, secure
  auth, validation, DB integrity, privacy, error recovery, provenance,
  automated/integration/E2E/performance/security testing, backup/restore,
  migration verification, logging/monitoring, deployment config, operational
  and user documentation. Target: zero *known* unresolved defects per closed
  milestone; absolute absence of bugs is never claimed.
- **Mandatory academic work:** literature review, financial methodology
  research, requirements/design, implementation, financial validation,
  required AI/user/comparative evaluation, original proposal commitments
  (O1–O9), thesis, defence. This is Scope A, not personal research.

## Out of scope (separate scopes, never FYP release blockers)

- Scope B personal research (RS-1, experimental classifiers, publication):
  see `PERSONAL_RESEARCH_SCOPE.md`.
- Scope C broker partnerships/commercialization: see
  `COMMERCIAL_PARTNERSHIP_SCOPE.md`. Essential *authorized data acquisition*
  (incl. PSX academic permission) stays in Scope A.

## Completion rule

Scope A completion is measured only against Scope A requirements
(FR-1–FR-30, O1–O9). Scope B/C progress never enters the percentage, and
Scope B/C incompletion never blocks Scope A delivery.
