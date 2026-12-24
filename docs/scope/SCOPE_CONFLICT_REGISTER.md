# Scope Conflict Register

Conflicts found while separating scopes (Master Prompt v2.0 §2/§12).
Resolution = the governing interpretation from 2026-12-24; historical
documents are preserved, superseding records are these scope docs.
No code/config was edited in this slice, so "fix" items are queued in
`../decisions/IMPLEMENTATION_CHANGE_PLAN.md`.

| # | Conflict | Sources | Resolution |
|---|---|---|---|
| SC-1 | "First version: US companies" vs equal US+Pakistan product requirement | AGENTS.md, charter, SRS FR-2 vs Master Scope/Master Prompt §2.1B | Equal two-market requirement governs; US/EDGAR is the implemented first dataset, not the product limit. AGENTS/charter wording to be updated in a later approved docs change. |
| SC-2 | Charter success = "All FR-1 to FR-24" vs FR-25–FR-30 adopted | charter vs Master Prompt §2.1E | FR-25–FR-30 are Scope A proposed enhancements; charter success criteria are incomplete, not wrong for FR-1–24. Do not present FR-25–30 as formally approved academic amendments. |
| SC-3 | FR-2 names SEC EDGAR specifically vs universal adapter rule | SRS vs AGENTS.md rule 5 | EDGAR is the first adapter; business logic stays market-independent (FR-29). SRS Word file wins wording conflicts; report, don't silently rewrite. |
| SC-4 | Pakistan dataset size: 5–10 vs 30 companies/5 sectors | Master Prompt §2.1B | 5–10 = validation stage; 30/5 sectors = engineering target. Neither is claimed achieved; PSX permission pending. |
| SC-5 | 30-company list "proposed — UNAPPROVED, awaiting team/supervisor" | `config/companies.yaml`, ADR-0010 | Candidate list is an internal team decision (category B/D), not a supervisor approval; O2 cohort still unverified at scale. |
| SC-6 | Supervisor approval required for thresholds/OBS-001/peers/auth numbers | `config/risk_rules.yaml`, `config/peers.yaml`, `config/rate_limits.yaml`, risk-rules.md (TODO(supervisor)) | Superseded by Decision Authority Policy: internal financial/engineering decisions. Config comments still say TODO(supervisor) — stale text, queued for the activation change; values remain null until then. |
| SC-7 | RS-1 / publication / broker outcomes implied as FYP completion items in older planning material | audit 00/15, thesis drafts | Removed from Scope A criteria (Scope B/C). Thesis must not present them as mandatory objectives. |
| SC-8 | Thesis numbers (4a096db-era) vs RM tree results (1683 backend tests etc., uncommitted) | thesis 2026-12-23 copy vs RM final report | Thesis sync incomplete pending final committed numbers; never mix local uncommitted numbers into a thesis describing `main`. See `../thesis/THESIS_CHANGE_REGISTER.md`. |
| SC-9 | 8-chapter thesis vs official 6-chapter template; repo check says confirmation required, owner record says 8 chapters supervisor-confirmed | thesis check 2026-12-22 vs owner record | Treat 8 chapters as confirmed per owner record; repo check document is stale on this point. Verify in writing before final submission. |
| SC-10 | FR-30 local demo vs "no sample data in UI / no-source = Not available" rule | Master Prompt §2.1E vs standing product rule | Demo must use real authorized data or clearly-labelled local fixtures outside the production UI path; never sample data presented as analysis. Design decision required before FR-30 implementation. |
| SC-11 | "Production-ready" objective vs unverified Postgres 18, live providers, native mobile, backup/staging | Master Prompt §2.1G vs RM final report Table F | Production readiness is the Scope A completion target, not a current claim. Current state: locally verified, externally unverified items listed honestly. |
| SC-12 | Competitor study/scraping suggested vs "confirmation later" | owner record 2026-12-22 | Scraping not approved; official sources/annual-report PDFs are ground truth until confirmed. Competitor study is a later Scope A academic task, not current work. |
