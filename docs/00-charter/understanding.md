# Understanding — AI-Based Investment Analysis and Decision Support System

FYP F-23-020, IIUI, BSCS. Supervisor: Dr. Jibran Mir. Group: Sohail Iqbal (5039-BSCS-F23), M. Umar Hassan (5012-BSCS-F23), Farhan Abid (5032-BSCS-F23), Ubaid Azam (5045-BSCS-F23). Date: 2026-12-06. Sources read: SRS Word file (Chapters 1–3, FR-1 to FR-18, NFR-1 to NFR-9), proposal (FR-1 to FR-14, M1–M10, O1–O9), defence slides (34/50, approved with minor revisions).

## Goal

A web and mobile, evidence-grounded decision-support system for companies in any market. The first version uses US companies. Filings come from SEC EDGAR. Prices come through a separate licensed provider adapter. Data is validated, stored in one market-independent canonical model, and analysed by fixed formulas and written risk rules. Peer comparison shows median and range only, no ranking, no "best company". Every important number has an Evidence record (source, period, formula, inputs). An LLM only explains validated results in plain words; a claim verifier checks every statement before display, with a deterministic fallback. No buy/sell/hold advice, no price prediction, no trading, no personalised advice. Educational tool only.

## Scope

In: companies in any market (first version: US companies), deterministic analysis, risk rules, peer comparison, evidence-based assistant, web app and mobile app, voice in the assistant, English and Urdu (Urdu right-to-left), user accounts and login (FR-19, added in BOOTSTRAP v2 — see Differences). Out: trading, price prediction, advice, personalised advice, BYOK (deferred). Any other market is added later through a data adapter, once licensed data exists; PSX is one example, not the only one.

## Modules and objectives

M1 acquisition (O2), M2 validation and canonical model (O2), M3 metrics (O3), M4 risk and divergence, at least 8 rules (O4), M5 peer comparison (O5), M6 evidence, snapshots, reporting (O6), M7 explanation and verification (O7), M8 assistant (O7), M9 web and mobile interface (O8), M10 testing and evaluation (O9), M11 accounts and login (O8, added in BOOTSTRAP v2). O1 (requirements, literature, architecture, database design) is covered by the docs. Dates: O1 Nov 2026, O2 Dec 2026, O3 Feb 2027, O4–O6 Mar 2027, O7–O8 Apr 2027, O9 May 2027.

## Stack

React 19 + TypeScript (web), React Native (mobile), Python + FastAPI + Pydantic v2 (backend), PostgreSQL 18 on Supabase, Docker, pytest. SEC EDGAR (data.sec.gov, free, no key) for filings only — it gives no prices. Primary licensed price provider: TBD. Tiingo Starter free is backup only. LLM provider, model and cost budget: TBD. Charting library and TypeScript/E2E test tools: TBD.

## Open questions

1. Confirm FR-19 / M11 login with the supervisor, and add it to the SRS Word file — or remove it. (See Differences, item 1.)
2. Approve or swap the 30-company / 5-sector candidate list for O2 (proposed, unapproved).
3. Decide the primary licensed price provider; confirm Tiingo backup only, Twelve Data as backup alternative, and the free-tier internal-use licence point.
4. Decide LLM provider, model and cost budget (NFR-9).
5. Confirm the NFR targets with the supervisor — they exist in the SRS as provisional (see Differences, item 4).
6. Choose the charting library and the TypeScript/E2E test tools.
7. Confirm React Native for the mobile app.
8. Is proposal §5.3 optional scope (sector threshold profiles, PDF report export, extra earnings-quality indicators) in or out of the 100% scope?
9. Fix the SRS heading defect: candidate company section as 3.8. (TODO(owner).)
10. Confirm the SRS template (senior CoWorkConnect thesis style) with the supervisor.
11. Confirm the Member 1–4 workload split and the M11 login owner; fill raci.md and CODEOWNERS.
12. Verify the current SEC EDGAR request limit (SRS NFR-8 states 10 requests per second).

## Differences found vs BOOTSTRAP v2 Section 2

1. **FR-19 / M11 login is not in any source file.** The SRS (§3 intro) states: "No user account or login requirement was given in the proposal. None is added here." BOOTSTRAP v2 adds FR-19 and M11 as "added after approval". That approval is the user's instruction, not a supervisor or panel approval. Per the prompt's own source order, the SRS wins — FR-19 needs supervisor confirmation and an SRS update before it is built.
2. **The FR short-name table in Section 2 is shifted by one and wrong.** It labels FR-3 "Financial metrics", FR-4 "Risk", FR-5 "Peer comparison", FR-6 "Evidence", FR-7 "Explanation", FR-8 "Assistant", FR-9 "Web interface", FR-10 "Testing", FR-11–FR-14 as assistant sub-items. The SRS (Table 3.1) says FR-3 is validation/canonical model, FR-4 metrics, FR-5/FR-6 risk, FR-7/FR-8 peers, FR-9/FR-10 provenance/report, FR-11 explanation, FR-12 assistant, FR-13 scope guard, FR-14 not-advice notice. The module table in Section 2 matches the SRS; only the FR short-name table is wrong. Fix it in Phase 4; `srs.md` must match the SRS Word file.
3. **The proposal names Yahoo Finance** (abstract, §8) as the candidate market-price source. BOOTSTRAP v2 and the SRS both supersede this: Yahoo is rejected, price provider is TBD, Tiingo is backup only.
4. **Section 2 understates the NFRs.** It lists NFR-3, O2, NFR-5 and NFR-9, and marks other NFR targets as TODO. The SRS (§3.2) and proposal (§3.3) already give provisional measurable targets for all of NFR-1 to NFR-9 (e.g. NFR-2: stored report ≤ 5 s, new analysis ≤ 30 s, 90% of assistant answers ≤ 15 s; NFR-1: ≥ 10 companies, 100% pass; NFR-7: ≥ 80% coverage; NFR-8: SEC ≤ 10 requests/second). Carry these into Phase 4; they are provisional, not missing.
5. **Proposal and slides are web-only.** Their final deliverable and O8/M9 are a web application. Mobile, voice and Urdu appear only in the SRS (FR-15 to FR-18) and BOOTSTRAP v2, as panel items. The proposal's deliverable wording is outdated.
6. **Two items appear only in BOOTSTRAP v2, not in any source file:** Twelve Data as a backup price alternative, and free Gemini suggested for demo/tests. Both need team confirmation; neither is a source fact. The "50% this semester" and "30–40% prototype before the final exam" targets are also prompt-only, not in the source files.
7. **Defence slides add context not in the other sources:** Fin-RATE 2026 (17 LLMs on SEC filings, best GPT-5 ~43% vs human experts 83–92%), PSX context (583,052 investor accounts, +48% FY2025-26), PSX tools (Capital Stake, Sarmaaya, Mettis), and an "After FYP" roadmap (approach PSX data holders, build the PSX adapter). Presentation context, not requirements.
8. **SRS defect confirmed:** the candidate company section sits unnumbered after §3.7 instead of as §3.8. TODO(owner): fix the heading in the SRS Word file, or confirm with the supervisor.

## Build rules carried forward (standing instruction)

No compromise on code quality. Everything universal: market-independent architecture — every market enters through a data adapter, never through hard-coded market logic. No hard-coded thresholds, weights or model names — config files only. Deterministic core. Every number shown has an Evidence record. No invented facts. No secrets in Git.
