# BOOTSTRAP.md: Project Setup and Full Build Instructions for the Coding Agent

**Project:** AI-Based Investment Analysis and Decision Support System
**Type:** Final Year Project (BSCS), International Islamic University Islamabad
**Project code:** F-23-020
**Supervisor:** Dr. Jibran Mir
**Version:** 2.0, 2026-12-06 (corrected version of v1.0)

---

## What changed in v2.0

1. Yahoo Finance is removed everywhere — it was rejected, do not use it.
2. SEC EDGAR gives filings and fundamentals only, not market prices.
3. Primary licensed price provider is still not decided — the agent must not pick one.
4. Tiingo Starter free is backup only, never primary; Twelve Data free is a named backup alternative.
5. The panel's 4 items (mobile, voice, English + Urdu, no AI icons) are accepted as full features, not open questions.
6. Mobile platform is React Native (proposed, confirm with team/supervisor).
7. Languages are English + Urdu, Urdu right-to-left, English default.
8. Requirement numbering is FR-1 to FR-24, not FR-001.
9. The SRS already exists as a Word file — the agent must not write a new SRS from the proposal alone.
10. A mobile app folder and Urdu i18n are added to the repo structure.
11. The 30-company / 5-sector list is added as a proposed candidate set, unapproved.
12. LLM provider, model, and cost budget are still not decided; BYOK is deferred, do not build it.
13. NFR targets are listed and marked provisional, pending supervisor confirmation.
14. Timeline is added: 50% of the project this semester, 100% production-ready by end of FYP-II.
15. Charting library and TypeScript/E2E test tools are listed as open decisions, not invented.
16. NEW FR-19: user accounts and login — added after approval, not in the original proposal.
17. NEW M11: Accounts and login module.
18. The goal is now a 100% complete production-ready system, not bootstrap only — a full build plan and a "Definition of done for 100%" are added.
19. The 4-member workload split is kept as a discussion draft only, not approved, with no member names.
20. NEW FR-21 (2026-12-06): documentation section — in-app docs with the full formula catalogue (SRS section 3.9, docs/04-specs/formulas.md), risk rules (docs/04-specs/risk-rules.md), how the system works and its limits. Built with the interface (M9), after the backend and first modules work. A formula with no documentation entry is not finished.
21. NEW FR-22 (2026-12-06): module APIs and public API — API-first design. Every module (M1–M11) has its own public API (api.py only + its own HTTP endpoints). Versioned (v1, version in the URL), OpenAPI generated from code, standard error shape, request IDs, structured logs, rate limiting, API keys (hashed, never logged, revocable, header only). Selling/sharing the API, payment, billing and a marketplace are NOT built now — design only makes them possible later.
22. NEW FR-23 (2026-12-06): security — written threat model, OWASP basics (no SQL injection, no XSS, safe sessions, HTTPS only), prompt-injection guard, no secrets in code/Git/logs/browser, dependency scanning on every build, audit log for sensitive actions, rate limiting and lockout (numbers provisional, supervisor). Two-factor authentication (2FA) is NOT built now.
23. NEW FR-24 (2026-12-06): error handling, reliability and recovery — one standard error shape (code, plain message in English and Urdu, request ID), never a stack trace to the user, fail closed, timeout + retry + safe fallback for every outside call, backups tested by restore, rollback in minutes, health endpoint and structured logs with alerts, staging before production. New SRS section 3.10 risk register (Table 3.19 top 5 risks; full register in docs/06-management/risk-register.md, 12 risks).

---

## Correction 2026-12-06: universal, not US-only

The system is universal and market-independent: it is built for any country's market, and any market is added through a data adapter. The first version uses US companies, because SEC EDGAR data is openly available — that is a starting point, not a limit. The application must never present itself as limited to one market. The old scope-limit wording must never be used again. PSX is one example of a later market, not the only later market.

---

## 0. How to use this file

1. Put this file in an empty Git repository. The three source files live in the Google Drive folder "BSCS FYP DOC" (and in `~/workspace/your_files/`): the SRS Word file (`fyp-srs-ai-investment-analysis.docx`), the proposal Word file (`IIUI_FYP_Proposal_AI_Investment Analysis.docx`), and the defence slides (`FYP_Proposal_Defense_IIUI.pptx`). They are NOT in this repo — read them from Drive. See `docs/README.md`.
2. Give this file to the coding agent as its **first and only task** for bootstrap. Bootstrap is Phases 0 to 8.
3. The agent works **phase by phase**, in order. It stops at every **GATE** and waits for a human to say "approved".
4. Bootstrap is **setup only**. The agent writes **no feature code** in Phases 0 to 8. Coding starts after the final gate, using the workflow in Section 5 and the full build plan in Section 7.
5. After bootstrap, the agent builds the whole system, 100%, following Section 7. Nothing is left out.

---

## 1. Rules for you (the agent)

1. **Setup only in bootstrap.** No real data fetching, no financial formulas, no risk rules, no LLM calls in Phases 0 to 8. Write only skeletons, config, docs, tooling, and one health endpoint.
2. **Do not invent facts.** If a fact is not in this file or in the SRS Word file (Google Drive folder "BSCS FYP DOC"), write `TODO(owner): <question>` and add it to the final report.
3. **Pin versions.** Look up the current stable version of every tool when you set up. Write exact versions in lock files. Do not trust memory.
4. **No secrets in Git.** Only `.env.example` with fake values.
5. **Small files, one job each.** Short sentences. Simple English in all docs.
6. **One commit per phase.** Message format: `bootstrap(phase-N): <what>`. After bootstrap, one commit per task, message format: `feat(mN): <what>` or `fix(mN): <what>`.
7. **Check after every phase.** Run the phase check. If it fails, fix it before you continue.
8. **When sources disagree, do not pick silently.** Use this order, and report the conflict:
   SRS Word file (Google Drive folder "BSCS FYP DOC") > supervisor ruling > `constitution.md` > `AGENTS.md` > `specs/` > `docs/` > code comments.
9. **Keep `AGENTS.md` short** (under 100 lines). Put rules in tools (linters, tests), not in long text.
10. **Do not do human-only actions** (see Section 6). List them in the final report.
11. **Do not build what is marked deferred or TBD.** BYOK is deferred. The primary price provider is TBD. Do not pick them yourself.

---

## 2. Project facts (source of truth for this setup)

**Goal.** A web-based and mobile, evidence-grounded decision-support system for companies in any market. The first version uses US-listed companies (SEC EDGAR filings + a licensed price provider). Pipeline: data, validation, metrics, risk and peer analysis, evidence. The LLM only explains validated results. Every statement is verified before display. It is an educational tool and gives no investment advice.

**Scope.** In: companies in any market (first version: US companies), deterministic analysis, risk rules, peer comparison, evidence-based assistant, user accounts and login, web app and mobile app, voice in the assistant, English and Urdu. Out: trading, price prediction, buy/sell/hold advice, personalised advice, BYOK (deferred).

**Market decision.** The system is universal and market-independent: it is built for any country's market, and any market is added through a data adapter. The first market is the US, because SEC EDGAR data is openly available; PSX is one example of a later market, and its data needs a proper licence. That is a starting point, not a limit. The system is market-independent: every market comes in through a data adapter, never through hard-coded market logic.

**Data sources.**
- SEC EDGAR APIs: official, free, no key. Gives filings and fundamentals (10-K, 10-Q, 8-K, XBRL). SEC does **not** provide market prices.
- Market prices need a separate licensed provider, through the price adapter. Primary provider: **TBD — no vendors yet. Do not pick one. List it as an open decision.**
- Backup only, never primary: Tiingo Starter free (daily prices only). Named backup alternative: Twelve Data free.
- Free-tier licence is internal-use only. Do not republish raw prices. Show only calculated metrics and reports. Confirm the licence point with the supervisor.
- Yahoo Finance: **rejected as a named provider. Do not use it.** No official API, terms bar automated collection, frequent throttling. Not even as a fallback in the named design.

**Post-approval changes (non-negotiable, panel-given, adopted as full features).** The project was approved with these changes, and the team decided to add all 4 as full features:
- Web app **and** mobile app (React Native — proposed, confirm with team/supervisor).
- Voice in the assistant (input and output only).
- English **and** Urdu, whole system, Urdu screens right-to-left, English default.
- **No AI icon** anywhere in the application, web or mobile, including the assistant screen. Neutral finance icons only.

**Stack.** Frontend web: React, TypeScript. Mobile app: React Native (proposed, confirm with team/supervisor). Backend: Python, FastAPI, Pydantic. Database: PostgreSQL (Supabase). Data: SEC EDGAR APIs for filings, licensed price provider (TBD) for prices. AI: hosted LLM API plus a Python claim verifier. Deploy and test: Docker, pytest. Charting library: **TBD, do not invent.** TypeScript/E2E test tools: **TBD, do not invent.**

**Modules and objectives.**

| Module | Name | Objective |
|---|---|---|
| M1 | Company search and data acquisition | O2 |
| M2 | Data validation and canonical model | O2 |
| M3 | Financial analysis engine | O3 |
| M4 | Risk and divergence detection engine (at least 8 rules) | O4 |
| M5 | Peer comparison engine | O5 |
| M6 | Evidence, provenance and reporting | O6 |
| M7 | Explanation and verification layer | O7 |
| M8 | Fundamental Analyst Assistant | O7 |
| M9 | Web interface | O8 |
| M10 | Testing and evaluation | O9 |
| M11 | Accounts and login | O8 |

O1 (requirements, literature review, architecture, database design) is covered by the docs.

**Requirements.** FR-1 to FR-14 are the original proposal requirements. FR-15 to FR-18 are the panel items. FR-19 is user accounts and login, added after approval. FR-20 is the public cover page, built later. FR-21 is the documentation section, added 2026-12-06 after discussion with the user. FR-22 is the module APIs and public API (API-first), added 2026-12-06 after discussion with the user. FR-23 is security and FR-24 is error handling, reliability and recovery, both added 2026-12-06 after discussion with the user. The full list lives in the SRS Word file and in `docs/01-requirements/srs.md`. Use FR-1 to FR-24 everywhere. Never use FR-001.

| Requirement | Short name |
|---|---|
| FR-1 | Company search and data acquisition |
| FR-2 | Data validation and canonical model |
| FR-3 | Financial metrics (deterministic) |
| FR-4 | Risk and divergence detection |
| FR-5 | Peer comparison (median/range, no ranking) |
| FR-6 | Evidence, provenance and reporting |
| FR-7 | Explanation and verification layer |
| FR-8 | Fundamental Analyst Assistant |
| FR-9 | Web interface |
| FR-10 | Testing and evaluation |
| FR-11 | Assistant: cited answers |
| FR-12 | Assistant: scope guard and no-advice rules |
| FR-13 | Assistant: deterministic fallback |
| FR-14 | System, data and deployment requirements |
| FR-15 | Mobile app (Must) |
| FR-16 | Voice in the assistant (Must) |
| FR-17 | English + Urdu, Urdu right-to-left (Must) |
| FR-18 | No AI icons anywhere (Must) |
| FR-19 | User accounts and login (Must) |
| FR-20 | Public cover page (Must, built later) |
| FR-21 | Documentation section (Must) |
| FR-22 | Module APIs and public API (Must) |
| FR-23 | Security (Must) |
| FR-24 | Error handling, reliability and recovery (Must) |

Note: the exact wording of FR-1 to FR-14 comes from the SRS Word file, not from memory. If this table and the SRS disagree, the SRS wins.

**30 companies / 5 sectors for O2 (proposed candidate set, UNAPPROVED, awaiting approve/swap).** Do not treat this list as final. Phased plan: start with companies from different sectors for the prototype, adopt all of these in the final year.
- Technology: AAPL, MSFT, NVDA, GOOGL, META, AVGO
- Health Care: JNJ, UNH, LLY, ABBV, MRK, PFE
- Financials: JPM, BAC, GS, MS, WFC, V
- Consumer Discretionary: AMZN, TSLA, HD, MCD, NKE, SBUX
- Industrials: CAT, GE, HON, RTX, UPS, BA
- Why this set: 6 per sector so peer comparison (median/range) works; banks test "not applicable" metric handling; fiscal year-ends differ (AAPL September, MSFT June, NVDA January, most others December) to test mismatched-year-end handling.
- `TODO(team): approve this list or swap companies/sectors.`

**LLM.**
- Provider and model: **TBD (OPEN). Do not invent them.**
- Cost budget: **TBD, fixed in FYP-I. Do not invent a number.**
- Free Gemini was suggested for demo/tests, not decided. `TODO(team): decide provider, model, cost budget.`
- BYOK (bring-your-own-key, user enters their own API key): **DEFERRED by the user on 2026-12-06. Do NOT build it.** It conflicts with NFR-5 (keys in server config, never in browser) and NFR-9 (fixed cost budget, cost per question measured), and it breaks reproducible evaluation. Login design must allow a secure encrypted key store LATER, but BYOK itself is out of scope for v2.

**NFR targets (PROVISIONAL — to confirm with supervisor).** Do not present these as final.
- NFR-3 evaluation: at least 50 questions, at least 95% of numerical claims matching evidence, verifier detects at least 90% of deliberately wrong figures.
- O2: ingestion for at least 30 US companies, 5+ sectors, flag 100% of seeded invalid records.
- NFR-5: provider and LLM credentials kept in server-side configuration, never sent to the browser.
- NFR-9: model version, token usage, latency, and estimated cost logged for every LLM request; cost per analysis/question reported; cost budget fixed in FYP-I.
- Other NFR targets (performance, availability, security): **TODO(supervisor): confirm numbers. Do not invent them.**

**Timeline.**
- FYP-I: Sep–Dec 2026. FYP-II: Jan–May 2027.
- This semester target: **50% of project work done**, Chapters 1–3 + 30–40% prototype (per Classroom notice) before the final exam, with supervisor internal review.
- Full target: **100% complete production-ready system by end of FYP-II.** Nothing missing. See Section 7 and the "Definition of done for 100%" in Section 4.

**Hard rules** (copy into `constitution.md` and `AGENTS.md`):

1. Every number shown to a user comes from deterministic code and has an Evidence record.
2. The LLM never extracts, calculates or invents numbers. It only explains validated results.
3. Every LLM statement passes the claim verifier. Unsupported claims are blocked.
4. No buy/sell/hold advice, no price prediction, no trading features, no personalised advice.
5. Universal and market-independent. The system is built for any country's market. Any market is added through a data adapter, never through hard-coded market logic. The first version uses US companies; that is a starting point, not a limit.
6. Respect data-source terms and rate limits. For SEC EDGAR: send a declared User-Agent with contact details and stay under the SEC request limit (verify the current limit). Do not republish raw prices from a free-tier provider.
7. No secrets in Git.
8. No "AI" icon or AI branding in the user interface, web or mobile, including the assistant screen. Neutral finance icons only.
9. User-visible text goes through i18n, in English and Urdu. No hard-coded strings. Urdu screens are right-to-left.
10. Thresholds, weights and model names live in config files, not in code.
11. Peer comparison shows median and range only. No ranking, no "best company".
12. Every figure has provenance. Analysis snapshots are immutable.
13. Login is required for saved analyses and assistant history. Auth data is stored securely, keys and tokens encrypted at rest.
14. API-first (FR-22): every module (M1–M11) has its own public API (api.py only + its own HTTP endpoints), versioned (v1, version in the URL), OpenAPI generated from code, standard error shape, request IDs, structured logs, rate limiting. API keys are hashed, never logged, revocable, header only. The API never exposes advice, prediction, trading, or raw data the source licence forbids sharing. No payment, billing, or API marketplace is built now.
15. Security (FR-23): written threat model, reviewed before each release. No SQL injection (ORM / parameterised queries only), no XSS (no raw HTML), safe sessions (httpOnly cookies or an equally safe method with a recorded reason, never localStorage), HTTPS only in production, security headers on. Prompt injection is blocked: the assistant only ever receives verified numbers and the user's question. No secret in code, Git, logs or the browser; keys rotate on a leak or when a person leaves; dependency scanning runs on every build. No personal data to the LLM. Audit log for sensitive actions. 2FA is NOT built now.
16. Error handling and recovery (FR-24): one standard error shape (code, plain message in English and Urdu, request ID); never a stack trace, database error or secret to the user. Fail closed — a failed check shows "not available", never a guessed number. Every outside call has a timeout, a retry with a pause, and a safe fallback; one dead provider never kills the whole system. Backups are tested by restore; a broken release rolls back in minutes; changes go to staging first, never straight to production.

**Team.** 4 members, roles only, no names in this file. Module ownership: `TODO(team): fill in docs/06-management/raci.md`. Discussion draft only, not approved: Member 1 — Data In; Member 2 — Analysis; Member 3 — Comparison and Screens, including mobile; Member 4 — Assistant, including voice and multilingual. Login (M11) ownership: Member 4 or a shared owner, to be decided — `TODO(team): decide login owner.` Do not assign a member name in code or docs until the team confirms.

---

## 3. Phases

### Phase 0: Read and confirm

- Read everything in the source files (Google Drive folder "BSCS FYP DOC"): the SRS Word file first, then the proposal, then the defence slides.
- The SRS Word file is the source of truth for requirements (FR-1 to FR-24), Chapters 1–3, and the senior thesis format. Do **not** write a new SRS from the proposal alone.
- Known defect in the SRS Word file: the candidate company section sits unnumbered after 3.7 instead of as 3.8. Do not fix it silently. Note it in the report as `TODO(owner): fix heading to 3.8 in the SRS Word file, or confirm with supervisor.`
- Write `docs/00-charter/understanding.md` (one page max): goal, scope, modules, objectives, stack, and a list of **open questions**.
- Compare it with Section 2. Report any difference.

**GATE 0:** a human confirms the understanding.

### Phase 1: Repository skeleton

Create this structure. Put a `README.md` (3 to 5 lines: purpose, inputs, outputs) in every module folder. Use `.gitkeep` for empty folders.

```
/
├── AGENTS.md  constitution.md  README.md  STATUS.md
├── CONTRIBUTING.md  CHANGELOG.md  Makefile
├── docker-compose.yml  .env.example  .gitignore  .pre-commit-config.yaml
├── .github/  (CODEOWNERS, pull_request_template.md, ISSUE_TEMPLATE/, workflows/ci.yml)
├── docs/
│   ├── source/        srs.docx, proposal.docx, defence.pptx
│   ├── 00-charter/    understanding.md, charter.md
│   ├── 01-requirements/   prd.md, srs.md, rtm.md
│   ├── 02-architecture/   architecture.md, sdd.md, decisions/
│   ├── 03-design/     database.md, api.md, ui-ux.md
│   ├── 04-specs/      formulas.md, risk-rules.md, evidence.md,
│   │                  llm-verification.md, data-sources.md, auth.md
│   ├── 05-quality/    test-plan.md, evaluation-plan.md, security-privacy.md
│   ├── 06-management/ project-plan.md, raci.md, risk-register.md
│   └── 07-delivery/   user-manual.md, deployment.md, demo-script.md
├── specs/
│   ├── _templates/    spec.md, plan.md, tasks.md
│   └── m1-acquisition/ ... m10-testing-evaluation/ m11-accounts/
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py
│   │   ├── core/      config, logging, errors
│   │   ├── contracts/ shared Pydantic models
│   │   └── modules/   _template, m1_acquisition, m2_validation, m3_analysis,
│   │                  m4_risk, m5_peers, m6_evidence, m7_explain_verify, m8_assistant,
│   │                  m11_accounts
│   ├── migrations/
│   └── tests/         unit, integration, golden, invariants, fixtures
├── frontend/          (M9, web app, React + TypeScript)
├── mobile/            (M9, mobile app, React Native — proposed, confirm with team/supervisor)
└── infra/
```

**Check:** all folders exist, and each module folder has a `README.md`.

### Phase 2: Root files

Create these files. Use the appendices for the content.

| File | Content |
|---|---|
| `AGENTS.md` | Appendix A (copy exactly, then fill the stack table in Phase 3) |
| `constitution.md` | Appendix B |
| `STATUS.md` | Appendix C |
| `README.md` | What the project is, how to run it in 5 steps, link to docs |
| `CONTRIBUTING.md` | Branch names, commit style, pull request rules, definition of done (Appendix F) |
| `CHANGELOG.md` | "Keep a Changelog" format, one `Unreleased` section |
| `.env.example` | Every setting, fake values, one comment per line. Include DB URL, LLM API key and model name, SEC User-Agent, log level, JWT/session secret (fake), password-reset settings. |
| `.gitignore` | Python, Node, Docker, `.env`, editor files |

**Check:** `AGENTS.md` is under 100 lines. `.env.example` has no real secret.

### Phase 3: Tooling

**Backend** (`backend/`)
- Python: current stable (3.12 or newer). Use one package manager (`uv` is suggested; confirm with the team). Lock file committed.
- Dev tools: `ruff` (lint and format), `mypy` in **strict** mode, `pytest` with coverage, `import-linter`, `alembic`, `pydantic-settings`.
- `import-linter` contracts: (1) modules import another module only through its `api.py`; (2) dependency direction is `m1 → m2 → m3 → m4, m5 → m6 → m7 → m8`, never backwards; (3) M11 (accounts) is cross-cutting: M8, M9, and mobile may use M11, M11 never imports feature modules; (4) no cycles.

**Frontend web** (`frontend/`)
- Vite, React, TypeScript in **strict** mode.
- ESLint, Prettier, Vitest.
- `react-i18next` set up with English **and** Urdu. No hard-coded user text. Urdu layout is right-to-left.
- `openapi-typescript` to generate API types into `frontend/src/api/generated/` (marked as generated, never edited by hand).
- Charting library: **TBD, do not invent.** `TODO(team): choose charting library.`

**Mobile** (`mobile/`)
- React Native (proposed, confirm with team/supervisor). TypeScript in **strict** mode.
- Same backend and same API as web. No separate analysis logic. Same verified results.
- Same i18n setup: English and Urdu, Urdu right-to-left. No AI icons.
- Mobile uses the generated API types or a shared types package — do not copy API shapes by hand.

**Infra**
- `docker-compose.yml` with `db` (PostgreSQL), `backend`, `frontend`. DB URL comes from `.env`. Supabase is used in the hosted setup later.
- `.pre-commit-config.yaml`: ruff, ESLint/Prettier, a secret scanner (for example gitleaks), whitespace fixes. Keep it fast. Slow checks (mypy, tests) run in `make check` and CI.

**Makefile targets**

```
setup  dev  fmt  lint  typecheck  test  test-golden
openapi  types  db-migrate  check  clean
```

`make check` runs: format check, lint, typecheck, import-linter, backend tests, frontend lint, typecheck and tests. One command. It must pass on a fresh clone.

Fill the stack table in `AGENTS.md` with the **exact pinned versions**.

**Check:** `make setup && make check` passes. `docker compose up` starts all three services.

### Phase 4: Docs skeleton

Create every file in `docs/` with this header and the section titles from the matching template in Appendix D.

```
---
id: DOC-<NAME>
title: <title>
version: 0.1
status: draft          # draft | review | approved
owner: TODO
last_updated: 2026-12-06
---
```

**ID formats** (use them everywhere so things can be tracked):

| Thing | ID |
|---|---|
| Objective | O1 to O9 |
| Module | M1 to M11 |
| Functional requirement | FR-1 to FR-24 |
| Non-functional requirement | NFR-1 to NFR-10 |
| Metric | MET-001 |
| Risk rule | RULE-001 |
| Test case | TC-001 |
| Decision | ADR-0001 |
| Project risk | RISK-001 |

**Pre-fill only from the SRS Word file and the proposal. Mark each item `status: proposed`.**
- `srs.md`: a living copy that **matches the SRS Word file** (FR-1 to FR-24, Chapters 1–3). Do not write a new SRS from the proposal alone. If `srs.md` and the SRS Word file disagree, the Word file wins — report the conflict.
- `rtm.md`: a table with columns `Objective | Requirement | Module | Spec | Code | Test | Status`. One row per requirement, FR-1 to FR-24.
- `architecture.md`: a Mermaid diagram of M1 to M11 and the data flow, including the price adapter, the mobile app, and M11 accounts. Mark unknown details `TODO`.
- `docs/04-specs/auth.md`: login and accounts spec (FR-19, M11). Mark it `status: draft`.
- `docs/04-specs/data-sources.md`: SEC EDGAR for filings, price provider TBD, Tiingo backup only, Twelve Data backup alternative, Yahoo rejected. No other price source.
- `decisions/` (ADRs, format in Appendix D):
  - `ADR-0001`: The system is universal and market-independent; the US is the first market, any other market later through an adapter. **Accepted.**
  - `ADR-0002`: Deterministic pipeline; the LLM only explains; claim verifier checks output. **Accepted.**
  - `ADR-0003`: Mobile app, React Native, same backend and same verified results as web. **Accepted** (panel item, non-negotiable). Platform is proposed, confirm with team/supervisor.
  - `ADR-0004`: Voice in the assistant, input/output only, same evidence, verification, scope guard, and no-advice rules. **Accepted** (panel item, non-negotiable).
  - `ADR-0005`: Languages English + Urdu, Urdu right-to-left, English default. **Accepted** (panel item, non-negotiable).
  - `ADR-0006`: LLM provider and model. **OPEN.**
  - `ADR-0007`: Primary licensed price provider. **OPEN.** Tiingo is backup only, never primary.
  - `ADR-0008`: User accounts and login (FR-19, M11), added after approval. **Accepted.**
  - `ADR-0009`: BYOK deferred, do not build. **Accepted** (user decision 2026-12-06).
  - `ADR-0010`: 30-company / 5-sector candidate list. **OPEN** (approve or swap).
  - `ADR-0011`: Package manager and project tooling choices made in Phase 3. **Proposed.**
  - `ADR-0012`: Charting library and TypeScript/E2E test tools. **OPEN.**
- `risk-register.md`: start with the limits named in the proposal (data coverage and licensing, verifier cannot remove all errors, educational use only), plus: price provider unconfirmed, LLM provider unconfirmed, login security, Urdu RTL layout.

**GATE 1:** a human reviews the docs skeleton and the open ADRs.

### Phase 5: Module specs

For each of M1 to M11 create `specs/mN-<name>/spec.md`, `plan.md`, `tasks.md` from `specs/_templates/`. Fill only:
- the title and the linked objective (O-number),
- a **one-line purpose** from the SRS/proposal,
- the module's public inputs and outputs as `TODO`.

Do not write requirements or tasks beyond what the SRS/proposal states.

**Check:** 11 spec folders exist. Each `spec.md` names its objective.

### Phase 6: Backend foundation (skeleton only)

Create only these things:
- `core/config.py`: typed settings from environment variables. One place, validated at start.
- `core/logging.py`: structured logs (JSON) with a request ID.
- `core/errors.py`: one standard error response shape for the whole API.
- `contracts/evidence.py`: **DRAFT** `Evidence` model (what a number came from: source, filing or field, formula, inputs, timestamp, version). Mark it `DRAFT: needs team approval`. This is the most important contract. Humans must review it.
- `contracts/auth.py`: **DRAFT** auth models (user, session/token, audit log event). Mark it `DRAFT: needs team approval`.
- `main.py`: FastAPI app with `GET /health`.
- `modules/_template/`: a tiny example module (`api.py`, `models.py`, `README.md`, one test) that new modules copy.
- A script that writes the OpenAPI file, and `make types` that generates frontend types from it.
- Alembic initialised, with **no tables** yet.

**Check:** `/health` returns OK. The OpenAPI file and frontend types generate without error.

### Phase 7: Test foundation

- `backend/tests/` folders: `unit`, `integration`, `golden`, `invariants`, `fixtures`.
- `pytest` markers: `unit`, `integration`, `golden`, `invariant`, `slow`.
- A **fake LLM client** fixture that returns fixed text. Tests never call a real LLM or the internet.
- `golden/README.md`: how to add a golden test. Pick a real company, calculate the answer **by hand**, store the input data in `fixtures/` and the expected result next to it, and say which tolerance is allowed. Expected files change only with an approved reason.
- Placeholder invariant tests, skipped with a reason that names the future module:
  - an LLM number with no Evidence record is blocked (M7),
  - every risk rule returns its evidence (M4),
  - a metric with missing input returns "not available", never a guess (M3),
  - a saved analysis or assistant history request without login is rejected (M11),
  - a peer comparison never returns a ranking or a "best company" (M5).

**Check:** `make test` passes (skips are reported, not hidden).

### Phase 8: Automation and final verification

- `.github/workflows/ci.yml` (assume GitHub; if the team uses another host, ask). Jobs: backend (lint, mypy, import-linter, tests), frontend (lint, typecheck, tests, build), generated-files check (OpenAPI and types are up to date), secret scan. CI runs `make check`.
- `.github/pull_request_template.md`: linked requirement ID and spec, tests added, docs updated, `STATUS.md` updated, `make check` passed.
- `.github/CODEOWNERS`: placeholders per module (`TODO(team)`).
- Issue templates: bug, task (task template = Appendix E).
- From a fresh clone, run: `make setup`, `make check`, `docker compose up`. Record the results.
- Write the bootstrap report and keep it outside the repo (project archive — see `docs/README.md`): what was created, commands and results, pinned versions, open questions, human actions needed.
- Update `STATUS.md`.

**GATE 2:** a human reviews the report. Bootstrap is done only after approval.

---

## 4. Definition of done

### Definition of done for bootstrap

- [ ] Fresh clone: `make setup && make check` passes.
- [ ] `docker compose up` starts db, backend, frontend. `/health` works.
- [ ] `AGENTS.md` is under 100 lines and has pinned versions.
- [ ] `constitution.md`, `STATUS.md`, `CONTRIBUTING.md` exist.
- [ ] All docs have a header, and IDs follow the format (FR-1 to FR-24, M1 to M11).
- [ ] 11 module spec folders exist. Open ADRs are marked OPEN. Panel ADRs are marked Accepted.
- [ ] `import-linter` contracts are active.
- [ ] No feature code exists. No secrets exist.
- [ ] Bootstrap report is written. Open questions are listed.

### Definition of done for 100% — complete production-ready system

The project is 100% done only when **every** box below is checked. Nothing is left out.

**Scope**
- [ ] All requirements FR-1 to FR-24 are built, tested, and linked in the RTM.
- [ ] All modules M1 to M11 are built, including M11 accounts and login.
- [ ] All NFRs are met or, if a target is provisional, confirmed with the supervisor and then met.
- [ ] Web app and mobile app both work, with the same backend and the same verified results.
- [ ] English and Urdu work across the whole system, Urdu right-to-left, no hard-coded strings.
- [ ] Voice input and output work in the assistant, under the same evidence and no-advice rules.
- [ ] No AI icon or AI branding anywhere, web or mobile.

**Data and analysis**
- [ ] SEC EDGAR ingestion works for at least 30 US companies, 5+ sectors, and flags 100% of seeded invalid records.
- [ ] Price data comes from the decided licensed provider through the adapter (not from Yahoo, not from an unlicensed source).
- [ ] All deterministic metrics are built and pass golden tests against hand-calculated values.
- [ ] At least 8 risk rules work, each returns its evidence, and divergence detection works.
- [ ] Peer comparison shows median and range only — no ranking, no "best company".
- [ ] Every figure has provenance. Analysis snapshots are immutable.

**Assistant**
- [ ] Assistant answers are cited, scope-guarded, and pass the claim verifier; unsupported claims are blocked.
- [ ] Deterministic fallback works when the LLM is unavailable or the answer cannot be verified.
- [ ] Evaluation: at least 50 questions, at least 95% of numerical claims matching evidence, verifier detects at least 90% of deliberately wrong figures.
- [ ] NFR-9: model version, token usage, latency, and estimated cost are logged for every LLM request; cost per question is reported.

**Accounts and login (FR-19, M11)**
- [ ] Registration, login, logout, password reset, change password, profile, and delete account all work.
- [ ] Passwords are stored with modern hashing (agent to pin the library, e.g. Argon2/bcrypt — `TODO(team): pin the library`).
- [ ] Sessions/tokens expire, login attempts are rate-limited, accounts lock out after repeated failures.
- [ ] Login is required for saved analyses and assistant history.
- [ ] Admin role exists (minimal: view users, disable account).
- [ ] Login events are in the audit log. Keys and tokens are encrypted at rest.
- [ ] Design allows a future encrypted BYOK key store, but BYOK is **not** built.

**Production readiness**
- [ ] Security: input validation on every endpoint, rate limits, secret handling, no secrets in Git, dependencies pinned and updated.
- [ ] Reliability: `/health` works, structured logs with request IDs, one standard error shape, Supabase Postgres backups in place.
- [ ] Performance targets are confirmed with the supervisor and met (`TODO(supervisor): confirm numbers — do not invent them`).
- [ ] Deployment: Docker, staging + production, CI passes, branch protection on, no direct pushes to `main`.
- [ ] Monitoring: logs, LLM cost/latency logging, error tracking in place.
- [ ] Accessibility and Urdu RTL checked on web and mobile.
- [ ] Documentation complete: user manual, deployment guide, demo script, SRS Word file and `srs.md` in agreement.
- [ ] Demo works end to end on web and mobile, with a real company, from search to report to assistant answer.

---

## 5. After bootstrap: how every feature is built

Use this workflow for all coding. (Spec-driven: the spec comes before the code.)

1. **Read** `STATUS.md` and the module's `specs/mN-*/`.
2. **Specify.** If the spec is missing or unclear, write `spec.md` (requirements with IDs, acceptance criteria as GIVEN / WHEN / THEN). Get approval.
3. **Plan.** Write `plan.md` (design, data, errors, tests, risks). Get approval.
4. **Tasks.** Write `tasks.md` (small checkbox tasks, each linked to a requirement ID and a test).
5. **Implement** one task at a time, with tests first or together.
6. **Check.** Run `make check`. Fix every failure. Never skip or weaken a test.
7. **Update** docs, RTM, `CHANGELOG.md`, `STATUS.md` (use the table in `AGENTS.md`).
8. **Open a small pull request.** One idea per PR. A human reviews.

---

## 6. Human-only actions (list these in the report)

- Create the Git repository and invite the team.
- Turn on branch protection: no direct pushes to `main`, CI must pass, at least one review.
- Add real secrets (LLM API key, SEC contact User-Agent, JWT/session secret, Supabase keys) to local `.env` and to CI secrets.
- Fill `CODEOWNERS` and `raci.md`, and confirm the Member 1–4 workload split and the M11 login owner.
- Decide the OPEN ADRs (LLM provider and model, primary price provider, 30-company list, charting library, test tools, NFR targets, performance targets).
- Check whether the supervisor or department requires a specific SRS or SDD template (the SRS Word file already follows the senior CoWorkConnect thesis style — confirm with the supervisor).
- Approve the DRAFT `Evidence` contract and the DRAFT auth contracts.
- Approve the cost budget (NFR-9) and the LLM provider/model.
- Confirm the price-provider licence point with the supervisor.
- Fix the SRS Word file heading defect (candidate company section as 3.8) or confirm it with the supervisor.

---

## 7. Full build plan — 100% of the system

Build in this order. Do not skip a step. Each module follows the Section 5 workflow (spec, plan, tasks, implement, check, docs, PR). A module is done only when its spec, code, tests, and docs are done and `make check` passes.

| Step | Module | What is built | Depends on |
|---|---|---|---|
| 1 | Contracts + canonical model (M2) | Evidence contract, shared Pydantic models, canonical company/statement/metric shapes, database schema | Bootstrap |
| 2 | Accounts and login (M11) | FR-19: registration, login, logout, password reset, change password, profile, delete account, sessions/tokens, rate limiting, lockout, admin role, audit log | Step 1 |
| 3 | Data acquisition (M1) | Company search, SEC EDGAR ingestion, price adapter (provider TBD), 30 companies / 5 sectors, data-quality report | Steps 1–2 |
| 4 | Validation (M2) | Validation rules, canonical model, seeded invalid/duplicate/mis-scaled records flagged (100%) | Step 3 |
| 5 | Metrics (M3) | Deterministic metrics library, trends, golden tests vs hand-calculated values for 10 companies; formula catalogue in docs/04-specs/formulas.md and SRS section 3.9 | Step 4 |
| 6 | Risk rules (M4) | At least 8 risk rules, divergence detection, each rule returns its evidence; rules documented in docs/04-specs/risk-rules.md and SRS section 3.9 | Step 5 |
| 7 | Peers (M5) | Peer comparison (median/range only, no ranking), mismatched year-end handling | Steps 5–6 |
| 8 | Evidence and reports (M6) | Provenance for every figure, immutable snapshots, structured report | Steps 5–7 |
| 9 | Explanation and verifier (M7) | Claim verifier, deterministic fallback, blocked unsupported claims | Steps 6, 8 |
| 10 | Assistant (M8) | Cited answers, scope guard, no-advice rules, voice input/output, English + Urdu answers | Steps 9, 2 |
| 11 | Interface (M9) | Web dashboard, mobile app (React Native), wireframes, no AI icons, Urdu RTL, voice screens, documentation section (FR-21) | Steps 5–10 |
| 12 | Evaluation (M10) | 50-question set, verifier injection tests, Urdu interface tests, golden tests, final evaluation report | Steps 1–11 |

**Why M11 is early:** saved analyses and assistant history need login. Building login after the assistant would force a rewrite. Build it in Step 2.

**Why M9 is late:** the interface shows verified results. It cannot be finished before metrics, risk, peers, evidence, and the verifier exist. Wireframes can be drafted early, but the working interface comes last.

**API-first (FR-22):** every module exposes its own versioned public API as it is built (api.py + its own `/api/v1/` endpoints, OpenAPI generated from code). The web app and mobile app use the same API. API design lives in `docs/03-design/api.md`. No payment, billing, or API marketplace is built.

**Semester plan.** This semester (FYP-I): Steps 1–6 plus Chapters 1–3 and the 30–40% prototype — 50% of the project. FYP-II: Steps 7–12, mobile + voice + Urdu polish, evaluation, production deployment — the remaining 50%, to 100%.

**Production readiness (throughout, not at the end).** Security, logging, error handling, backups, CI, branch protection, and docs are part of every step, not a final rush. See the "Definition of done for 100%" in Section 4.

---

# Appendices

## Appendix A: `AGENTS.md` (copy exactly)

```markdown
# AGENTS.md

## What this is
Web-based and mobile, evidence-grounded investment analysis support for companies in any market (first version: US companies).
Educational only. No investment advice. University final year project (IIUI), F-23-020.
Pipeline is deterministic: data → validation → metrics → risk and peers → evidence.
The LLM only explains validated results. A claim verifier checks every statement before display.

## Hard rules (never break)
1. Every number shown to a user comes from deterministic code and has an Evidence record.
2. The LLM never extracts, calculates or invents numbers. It only explains validated results.
3. Every LLM statement passes the claim verifier. Unsupported claims are blocked.
4. No buy/sell/hold advice, no price prediction, no trading features, no personalised advice.
5. Universal and market-independent. The system is built for any country's market. Any market is added through a data adapter, never through hard-coded market logic. The first version uses US companies; that is a starting point, not a limit.
6. Respect data-source terms and rate limits. Do not scrape sources that do not allow it.
   SEC EDGAR gives filings, not prices. Yahoo Finance is rejected — do not use it.
   Primary price provider is TBD; Tiingo is backup only, never primary.
7. No secrets in Git. Use .env (see .env.example).
8. No "AI" icon or AI branding in the user interface, web or mobile, including the assistant screen.
   Neutral finance icons only.
9. User-visible text goes through i18n, in English and Urdu. No hard-coded strings.
   Urdu screens are right-to-left.
10. Thresholds, weights and model names live in config files, not in code.
11. Peer comparison shows median and range only. No ranking, no "best company".
12. Every figure has provenance. Analysis snapshots are immutable.
13. Login is required for saved analyses and assistant history. Auth data is stored securely.
14. API-first (FR-22): every module (M1–M11) has its own public API (api.py only + its own HTTP endpoints), versioned (v1, version in the URL), OpenAPI generated from code, standard error shape, request IDs, structured logs, rate limiting. API keys are hashed, never logged, revocable, header only. The API never exposes advice, prediction, trading, or raw data the source licence forbids sharing. No payment, billing, or API marketplace is built now.
15. Security (FR-23): written threat model, reviewed before each release. No SQL injection (ORM / parameterised queries only), no XSS (no raw HTML), safe sessions (httpOnly cookies or an equally safe method with a recorded reason, never localStorage), HTTPS only in production, security headers on. Prompt injection is blocked: the assistant only ever receives verified numbers and the user's question. No secret in code, Git, logs or the browser; keys rotate on a leak or when a person leaves; dependency scanning runs on every build. No personal data to the LLM. Audit log for sensitive actions. 2FA is NOT built now.
16. Error handling and recovery (FR-24): one standard error shape (code, plain message in English and Urdu, request ID); never a stack trace, database error or secret to the user. Fail closed — a failed check shows "not available", never a guessed number. Every outside call has a timeout, a retry with a pause, and a safe fallback; one dead provider never kills the whole system. Backups are tested by restore; a broken release rolls back in minutes; changes go to staging first, never straight to production.

## Stack (exact versions)
| Layer | Tool | Version |
|---|---|---|
| (filled in Phase 3) | | |

## Commands
make setup | dev | fmt | lint | typecheck | test | test-golden | openapi | types | db-migrate | check
Always run `make check` before you finish. Fix failures. Never skip or weaken tests.

## How to work
1. Read STATUS.md, then the spec in specs/<module>/ for your task.
2. No spec for the task? Write spec.md, plan.md, tasks.md first. Ask for approval. Do not code without a spec.
3. Small changes. One idea per pull request.
4. Add or update tests with every change. A bug fix needs a new test.
5. Update docs and STATUS.md (see the table below).
6. If a doc and the code disagree, or a spec is unclear, stop and ask. Do not guess.
7. If the SRS Word file and a doc disagree, the SRS Word file wins. Report the conflict.

## Module rules
- Modules live in backend/app/modules/<name>/. Other modules import only <name>/api.py.
- Shared data shapes live in backend/app/contracts/. Do not copy them.
- Direction: m1 → m2 → m3 → m4, m5 → m6 → m7 → m8. Never backwards (import-linter checks this).
- M11 (accounts) is cross-cutting: M8, M9, and mobile may use M11. M11 never imports feature modules.
- Copy modules/_template/ for a new module.

## If you change X, also update Y
| Change | Also update |
|---|---|
| Formula | docs/04-specs/formulas.md, SRS section 3.9, golden tests, RTM |
| Risk rule | docs/04-specs/risk-rules.md, SRS section 3.9, rule tests |
| API endpoint | run `make openapi types`, API tests, docs/03-design/api.md |
| API design | docs/03-design/api.md, OpenAPI + generated types, API tests, RTM (FR-22) |
| Database table | migration, docs/03-design/database.md, Pydantic model |
| Auth or login | docs/04-specs/auth.md, auth tests, RTM (FR-19) |
| Big decision | new ADR in docs/02-architecture/decisions/ |
| Any task | STATUS.md, CHANGELOG.md |

## Do not touch without asking
Applied migrations. Expected files in backend/tests/golden/. Generated files
(frontend/src/api/generated/). constitution.md. The SRS Word file (Google Drive folder "BSCS FYP DOC" and ~/workspace/your_files/fyp-srs-ai-investment-analysis/ — the repo keeps only the living copy docs/01-requirements/srs.md).

## Known mistakes (add a line whenever an agent gets something wrong)
- (none yet)

## More detail
docs/02-architecture/architecture.md · docs/01-requirements/srs.md · docs/04-specs/ · specs/
```

> Humans: read this file and edit it by hand. Keep only lines an agent would get wrong without them.

## Appendix B: `constitution.md` (draft)

```markdown
# Project Constitution

These principles guide every decision. A change here needs team approval and an ADR.

1. **Evidence first.** No number without a traceable source and calculation.
2. **Deterministic core.** Data, metrics, risk rules and peer analysis are plain code, not model guesses.
3. **The LLM explains; it does not decide.** It only explains validated results, and a verifier checks it.
4. **Honest limits.** Educational tool. No advice, no prediction. Show limits and data gaps clearly.
5. **Traceability.** Every objective links to requirements, code and tests (see the RTM).
6. **Small, safe changes.** Spec before code. Tests with every change. `make check` before every merge.
7. **Reproducible.** Same input gives the same output. Versions are pinned. Setup is one command.
8. **Respect data rules.** Follow source terms, licences and rate limits. Protect secrets.
   SEC gives filings, not prices. Yahoo is rejected. Price provider is TBD; Tiingo is backup only.
9. **Clear for everyone.** Simple English in docs. Decisions are written in the decision log.
10. **Accounts are part of the system.** Login protects saved work and history. Auth is secure by design.
11. **One system, two screens.** Web and mobile share one backend and one set of verified results.
```

## Appendix C: `STATUS.md` (template)

```markdown
# STATUS

Last updated: 2026-12-06 by <name or agent>

## Current phase
Bootstrap (Phase <N>) / Build (Step <N>)

## Done
- (empty)

## In progress
- (empty)

## Next
- (empty)

## Blocked / open questions
- (empty)
```

## Appendix D: Templates

**`specs/_templates/spec.md`**

```markdown
# Spec: <module or feature>
Objective: O<n>   Module: M<n>   Status: draft

## Purpose
<one or two lines>

## Requirements
- FR-n: <the system must ...>

## Acceptance criteria
- GIVEN <state> WHEN <action> THEN <result>   (covers FR-n)

## Inputs and outputs (link to contracts)
## Out of scope
## Open questions
```

**`specs/_templates/plan.md`**

```markdown
# Plan: <module or feature>
## Approach
## Files and modules touched
## Data and contracts
## Errors and edge cases
## Test strategy (unit, golden, invariant)
## Risks
```

**`specs/_templates/tasks.md`**

```markdown
# Tasks: <module or feature>
- [ ] T001 <small task>  (FR-n, TC-xxx)
- [ ] T002 [P] <task that can run in parallel>  (FR-n, TC-xxx)
```

**ADR (`docs/02-architecture/decisions/ADR-0000-title.md`)**

```markdown
# ADR-0000: <title>
Status: proposed | accepted | OPEN | superseded
Date: YYYY-MM-DD
## Context
## Decision
## Why
## Consequences
```

## Appendix E: Task brief (use for every later task)

```markdown
## Task: <short name>
Goal: <one sentence>
Spec: specs/mN-.../spec.md (FR-n)
Files to change: <list>
Files NOT to change: <list>
Acceptance: <GIVEN / WHEN / THEN>
Checks that must pass: make check (plus <specific tests>)
Docs to update: <from the "If you change X" table>
```

## Appendix F: Definition of done (for every task)

- [ ] Code matches the spec and the acceptance criteria.
- [ ] Tests added or updated. `make check` passes.
- [ ] Docs, RTM, `CHANGELOG.md` and `STATUS.md` updated.
- [ ] No hard rule broken. No secret committed.
- [ ] Pull request is small, linked to a requirement ID, and reviewed by a human.
- [ ] If the task touches login, auth tests and `docs/04-specs/auth.md` are updated.
- [ ] If the task touches the interface, English and Urdu are both checked, and no AI icon is added.
