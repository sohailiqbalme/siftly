# Requirements Ownership Matrix

Sources: FR-1–FR-24 wording/priority from `docs/01-requirements/srs.md`
(SRS Word file wins conflicts — AGENTS.md rule 7 of "How to work");
FR-25–FR-30 titles from Master Prompt v2.0 §2.1E and `docs/audit/15_*`
(absent from repo specs/code at audit; still unimplemented);
O1–O9 from `docs/00-charter/charter.md`. Implementation status is the
RM-02–RM-07 final report position (local, uncommitted) — "built" never
means verified on PostgreSQL 18 / live providers / native devices, which
remain open (see `../decisions/DOCUMENTATION_CONSISTENCY_REPORT.md`).
All FR-1–FR-30 and O1–O9 are **Scope A**; RS-1 is **Scope B**.

| ID | Title (short) | Scope | Priority / status class | Implementation | Thesis | Verification |
|---|---|---|---|---|---|---|
| FR-1 | Company search/select | A | Must, approved | Built | Ch.3/5 | Unit/integration/E2E |
| FR-2 | Statements + prices via adapter | A | Must, approved (EDGAR-first wording; universal adapters) | Built (US/EDGAR; PSX adapter pending permission) | Ch.3/5 | Integration, provider tests |
| FR-3 | Validation, canonical model, data-quality indicator | A | Must, approved | Built; legacy duration-unknown partial | Ch.3/5/6 | Validation suites, seeded invalid records |
| FR-4 | 26 metrics, trends, NA/insufficient-data | A | Must, approved | Built, formula v1.1.0 | Ch.3/5, App. | Golden fixtures, edge matrix |
| FR-5 | 8 deterministic risk rules, structured findings | A | Must, approved | Built; threshold legs await D103 activation | Ch.3/5 | Rule suites |
| FR-6 | Configurable thresholds, version recorded | A | Should, approved | Built (config, versioning); values null until activation | Ch.3/5 | Config validation tests |
| FR-7 | Peer selection/suggestion | A | Must (suggestion: Should), approved | Built | Ch.3/5 | Peer suites |
| FR-8 | Peer median/range, no ranking, not-comparable states | A | Must, approved | Built, min_peers=3 | Ch.3/5/6 | Peer eligibility tests |
| FR-9 | Provenance, labelling, immutable snapshots | A | Must, approved | Built (peer provenance limits recorded) | Ch.3/5 | Integration, snapshot tests |
| FR-10 | Tables/charts, structured report, evidence view | A | Must, approved | Built (web; mobile parity partial) | Ch.5 | E2E smoke (mocked API) |
| FR-11 | Evidence-only explanations, claim verification | A | Must, approved | Built | Ch.3/5/6 | Verifier/benchmark suites |
| FR-12 | Assistant Q&A, classification, deterministic answers | A | Must, approved | Built; manual rows C03/C06/C08 unsigned | Ch.5/6 | Deterministic benchmark 62/62 auto |
| FR-13 | Scope decline/redirect (advice, prediction) | A | Must, approved | Built | Ch.3/5 | Guard tests EN/UR |
| FR-14 | Educational-use notice | A | Must, approved | Built | Ch.5 | UI tests |
| FR-15 | Mobile app, web feature parity | A | Must, approved (panel) | Partial: jsdom-tested; native projects/real-phone unverified | Ch.5/7 | Mobile Vitest; device run pending |
| FR-16 | Voice in/out via same pipeline | A | Must, approved (panel) | Partial: adapters built, key-blocked, live voice unverified | Ch.5/7 | Unit; live run pending |
| FR-17 | English/Urdu, RTL | A | Must, approved (panel) | Built (key parity); real-browser RTL unverified | Ch.5/6 | i18n parity tests |
| FR-18 | No AI-character iconography | A | Must, approved | Built | Ch.5 | UI review |
| FR-19 | Accounts/login, private saved work | A | Must, panel addition | Built (read-endpoint gating D54 open) | Ch.3/5 | Auth/security suites |
| FR-20 | Public cover page | A | Must (later), panel addition | Partial/later | Ch.5 | UI tests |
| FR-21 | In-app documentation, formula catalogue | A | Must, panel addition | Built | Ch.5, App. | Docs/UI tests |
| FR-22 | API-first, versioned module APIs | A | Must, panel addition | Built | Ch.3/4 | OpenAPI drift, API tests |
| FR-23 | Security, threat model | A | Must, panel addition | Built locally; TLS (D62) open | Ch.3/6 | Security suites |
| FR-24 | Fail-safe errors, backup/rollback/staging | A | Must, panel addition | Partial (D63: backup/staging unverified) | Ch.3/6 | Error-shape tests; restore drill pending |
| FR-25 | Dated external events | A | Proposed enhancement | Not implemented (OBS-001 is a narrow precursor, not FR-25) | Proposed design only | Future spec + tests |
| FR-26 | Issuer exposure mapping | A | Proposed enhancement | Not implemented (design subsection only) | Proposed design only | Future spec + tests |
| FR-27 | What-if scenario calculations | A | Proposed enhancement | Not implemented | Proposed only | Future spec + tests |
| FR-28 | Saved research/watchlists/notes/comparisons | A | Proposed enhancement | Not implemented (device-local watchlist only) | Proposed only | Future spec + tests |
| FR-29 | Universal provider conformance | A | Proposed enhancement | Partial (adapter architecture exists; conformance suite absent; PSX adapter pending) | Proposed + partial | Conformance suite (future) |
| FR-30 | Local demonstration capability | A | Proposed enhancement | Partial (free-provider, key-blocked; no seeded demo data) | Proposed only | Demo run (future) |
| RS-1 | Independent research experiment | B | Optional research | Not started; never blocks A | Separate; must not appear as FYP objective | Research protocol (Scope B) |

| Objective | Scope | Content (charter) | Status |
|---|---|---|---|
| O1 | A | Requirements, literature review, architecture, DB design | Done as documents; SRS/thesis sync pending final numbers |
| O2 | A | Ingestion ≥30 companies, 5+ sectors, flag 100% seeded invalid | Partial: candidate list proposed/unapproved; both-country cohorts unverified |
| O3 | A | Metrics | Built, golden-verified locally |
| O4 | A | Risk rules | Built; D103 activation pending (internal decision recorded) |
| O5 | A | Peer comparison | Built locally |
| O6 | A | Evidence and reporting | Built locally, recorded limits |
| O7 | A | Explanation and assistant | Built; human benchmark sign-off pending |
| O8 | A | Interface (web, mobile, login) | Web built; native mobile unverified |
| O9 | A | Testing and evaluation | Partial: user study (D61), baseline (D60), Postgres/live runs open |

Acceptance criteria per requirement remain those in the SRS/RTM
(`docs/01-requirements/rtm.md`); this matrix assigns ownership, it does not
replace acceptance criteria. Dependencies: FR-25–FR-30 depend on FR-2/FR-9
evidence infrastructure and authorized data; none is an RM-02–RM-07
acceptance criterion.
