# Documentation — start here

This is the single entry point for the whole project. If you know nothing about this
project, read this file first. After it, you can find the main documents from the
map in section 5. The map covers the main documents, not every log and benchmark
file; section 7 is a dated snapshot, and STATUS.md is the current state.

## 1. What we are building

An **AI-Based Investment Analysis and Decision Support System** — a web app and a mobile
app that give evidence-grounded fundamental analysis of listed companies. It loads
company filings (SEC EDGAR), loads market prices through a separate licensed provider,
validates the data, calculates metrics with fixed deterministic formulas, applies
written risk rules, compares a company with its peers (median and range only — no
ranking, no "best company"), and shows every figure with its source. An LLM assistant
only explains results that are already calculated and verified, with a claim verifier
checking every statement and a deterministic fallback. It is an educational tool.

It does **not** do: buy/sell/hold advice, price prediction, trade execution, or
personalised advice. No trading features of any kind.

This is IIUI BSCS Final Year Project **F-23-020**. Group of four 7th-semester students
(Sohail Iqbal, M. Umar Hassan, Farhan Abid, Ubaid Azam), supervisor **Dr. Jibran Mir**.
Proposal defended 2026-11-18: **34/50, Approved with minor revisions**.

## 2. Why

General AI tools (GPT-5, Gemini and the rest) give nice-sounding answers about
companies but hallucinate numbers — on SEC filings the best model scores about 43%
against human experts at 83–92% (Fin-RATE 2026). This system is built the other way
round: the numbers are calculated by fixed formulas from the real filing, every figure
is traced to its source, and the AI is only allowed to explain numbers that already
passed a verifier. People do not pay for answers; they pay for answers they can check,
repeat, and show to someone else. The system is also built for Pakistani users the big
tools ignore: full Urdu interface (right-to-left), voice input and output, and a mobile
app — and it is designed to work for any country's market later, starting with the US.
PSX is one possible future market via a data adapter (presentation context in
`docs/00-charter/understanding.md`, not a requirement); no PSX pilot is planned.

## 3. Who it is for

- **Students and new investors** who cannot read English filings — they ask in Urdu
  (or English) and see where every number came from.
- **Teachers and supervisors** who need a report they can check and grade.
- **The panel and the supervisor**, who review Chapters 1–3 and the prototype.

## 4. How it works (the pipeline, in one paragraph)

Data comes in through a provider adapter (SEC EDGAR for filings, a licensed provider
for prices), then it is validated and normalised into one canonical model, then fixed
formulas calculate the metrics, then risk rules and peer comparison run on those
metrics, then every result is stored with its evidence (provider, period, formula,
inputs, result) as an immutable snapshot, and only then does the assistant explain
the result — with every statement verified against the evidence before it is shown.
The pipeline is deterministic: the same input gives the same output. Modules are
M1–M11 (see `docs/02-architecture/architecture.md`); each module has its own public
API, and if one module is empty, broken or missing, the rest of the system still works.

## 5. Map — the main documents in this repo, and where the rest lives

### Root documents
- `README.md` — how to set up and run the project.
- `AGENTS.md` — the hard rules every agent must follow (20 rules). Read it before
  doing any work.
- `BOOTSTRAP.md` — the bootstrap instructions (Phases 0–8) and the full build plan.
- `STATUS.md` — current phase, what is done, what is next, what is blocked.
- `CHANGELOG.md` — version history.
- `CONTRIBUTING.md` — how to contribute (branches, reviews, commits).
- `constitution.md` — the 14 principles every decision must follow.

### `docs/00-charter/` — why this project exists
- `charter.md` — project charter: goal, scope, people.
- `understanding.md` — one-page understanding of the project, its sources, and the
  12 open questions (read this second, after this file).

### `docs/01-requirements/` — what the system must do
- `prd.md` — Product Requirements Document.
- `srs.md` — living copy of the SRS (Chapters 1–3). The SRS **Word file is the source
  of truth** and wins on any conflict; it lives in Google Drive folder "BSCS FYP DOC"
  and in `~/workspace/your_files/fyp-srs-ai-investment-analysis/` (working copy plus
  v1–v5 backups). The Word file is currently v5: 409 paragraphs, 22 tables, FR-1 to
  FR-24, NFR-1 to NFR-10.
- `rtm.md` — Requirements Traceability Matrix: every requirement linked to its
  design, code and tests.

### `docs/02-architecture/` — how the system is shaped
- `architecture.md` — system architecture, modules, data flow, SDLC, folder and file
  rules in full detail.
- `sdd.md` — Software Design Document.
- `decisions/` — Architecture Decision Records, ADR-0001 to ADR-0015. Read these
  before changing a big decision: ADR-0001 universal/market-independent, ADR-0002
  deterministic pipeline, ADR-0003–0005 mobile/voice/Urdu, ADR-0006 LLM provider (open),
  ADR-0007 price provider (open), ADR-0008 login, ADR-0009 BYOK deferred, ADR-0010
  30-company list, ADR-0011 tooling, ADR-0012 charting/test tools (open), ADR-0013
  SDLC iterative-incremental, ADR-0014 modular monolith and by-feature folders,
  ADR-0015 password hashing (Argon2id).

### `docs/03-design/` — detailed design
- `api.md` — module APIs and the public API (FR-22): versioned, OpenAPI, API keys.
- `database.md` — database design.
- `ui-ux.md` — UX/UI design. Wireframes are drawn from the built screens:
  `specs/m9-interface/wireframes.md` plus 10 web screenshots in
  `specs/m9-interface/wireframes/` (see section 7).
- `coding-standards.md` — file, folder and naming rules in full detail. The rule is:
  **one file, one function** — a file does exactly the one job its name says, nothing
  else. **There is no limit on lines**: a file is split only when it starts doing a
  second job, not when it reaches a number.

### `docs/04-specs/` — the rules the code must follow
- `assistant.md` — the M8 assistant: classifier, cited answers, history, voice (FR-12, FR-13, FR-16, FR-17).
- `auth.md` — accounts and login (FR-19).
- `contracts.md` — the shared Pydantic contracts and their version (FR-22).
- `data-sources.md` — SEC EDGAR and price providers, terms and rate limits.
- `evidence.md` — the Evidence record: what every number must carry.
- `explanation.md` — the M7 explanation and claim-verification layer (FR-11, FR-13, FR-14).
- `formulas.md` — the full formula catalogue: 26 formulas, each with formula, inputs,
  source and a worked example.
- `interface.md` — the M9 web and mobile screens (FR-15, FR-17, FR-18, FR-20, FR-21).
- `llm-verification.md` — the claim verifier: how LLM statements are checked.
- `metrics.md` — the M3 metrics engine: 26 formulas, trends, golden tests (FR-4).
- `peers.md` — the M5 peer comparison engine: median and range only (FR-7, FR-8).
- `report.md` — the M6 structured report and evidence view (FR-9, FR-10).
- `risk.md` — the M4 risk engine: 8 rules, thresholds, endpoints (FR-5, FR-6).
- `risk-rules.md` — the 8 risk rules, with thresholds in config (provisional).
- `validation.md` — the M2 validation engine: 15 rules VAL-001–VAL-015 (FR-3).

### `docs/05-quality/` — how we prove it works
- `test-plan.md` — test plan (unit, integration, golden, invariant tests).
- `evaluation-plan.md` — the 50-question evaluation: ≥95% of claims matching evidence,
  verifier catching ≥90% of deliberately wrong figures.
- `evaluation-report.md` — the Step 12 measured results against NFR-1–NFR-10, with
  the committed run logs alongside it.
- `open-llm-comparison-protocol.md` — the protocol for the NFR-3 leg 3 open-LLM
  baseline run (BLOCKED until a provider, model and budget are chosen, D60).
- `security-privacy.md` — security rules (FR-23): threat model, OWASP basics, prompt
  injection, secrets, audit log.
- `user-study-protocol.md` — the protocol for the NFR-6 usability study with 10–15
  users (BLOCKED until participants are recruited, D61).

### `docs/06-management/` — running the project
- `pending-decisions.md` — the open decisions for the end-of-project session
  (per-step D0–D5, D9–D64, review items R01–R12, developer findings D-M01–D-M17).
- `project-plan.md` — project plan and timeline (FYP-I Sep–Dec 2026, FYP-II Jan–May 2027).
- `raci.md` — roles and responsibilities (Member 1–4, discussion draft, not approved).
- `risk-register.md` — 12 risks with likelihood, impact, mitigation and owner.

### `docs/07-delivery/` — shipping it
- `deployment.md` — deployment guide (Docker, staging before production).
- `user-manual.md` — user manual (grows as screens are built).
- `demo-script.md` — demo script for the panel.

### `specs/` — build specs, one folder per module
- `specs/_templates/` — spec, plan and tasks templates.
- `specs/m1-acquisition/` … `specs/m11-accounts/` — each module's spec.md, plan.md and
  tasks.md. No code without a spec.
- `specs/frontend-v3/` — the v3 web frontend rebuild: spec.md, plan.md, tasks.md
  (10 screens, replaces the Step 11 web screens; mobile keeps Step 11).

### Code (not docs, but where it lives)
- `backend/` — FastAPI backend: `app/modules/` (one folder per module, `api.py` only
  as the public door), `app/core/`, `app/contracts/`, `backend/alembic/` (migrations), `tests/`.
- `frontend/` — React + TypeScript web app. `mobile/` — React Native app.
- `infra/` — Docker files.

## 6. What is NOT in this repo (on purpose)

- **Source files (SRS, proposal, defence slides):** Google Drive folder "BSCS FYP DOC"
  (SRS file ID `15OKkJGtAsU7qRi57VGucTQ4caPXgLFOz`). They are binary Office files and
  live in Drive, not in Git.
- **Research notes:** the senior-thesis gap check and the old-repo understanding
  report were removed from the repo on 2026-12-06 and archived at
  `~/workspace/your_files/fyp-archive/` (byte-for-byte copies; Git history also keeps
  them). They are background reading, not product docs.
- **The bootstrap report:** also archived at `~/workspace/your_files/fyp-archive/
  docs/06-management/bootstrap-report.md`.
- **CI:** `.github/workflows/ci.yml` is live on the remote (origin/main) and runs
  on every push.

## 7. State snapshot (2026-12-10, historical — see STATUS.md for current)

- **Steps 1–12 are built and verified — the complete build.** Step 1 contracts +
  canonical model (M2), Step 2 login (M11, Argon2id, server-side sessions), Step 3
  data acquisition (M1, SEC EDGAR + fake price adapter), Step 4 validation (M2, 15
  rules VAL-001–VAL-015 in 3 tiers + outcome persistence), Step 5 metrics engine
  (M3, 26 formulas + trends, golden tests for 10 companies), Step 6 risk rules
  (M4, 8 rules), Step 7 peer comparison (M5, median and range only), Step 8
  evidence and reports (M6, structured report + evidence view per figure),
  Step 9 explanation and verification (M7, claim verifier + deterministic
  fallback), Step 10 assistant (M8, cited answers, history, voice), Step 11
  interface (M9, at the time the same 8 screens on web and mobile, EN + UR,
  wireframes in
  `specs/m9-interface/wireframes.md` + 10 web screenshots), Step 12 evaluation
  (M10, measured against NFR-1–NFR-10 — see `docs/05-quality/evaluation-report.md`).
  Remote main is `64600f1` (the complete build plus the frontend v3 rebuild).
  Agent Review Team pass 3 (2026-12-10, local HEAD `a7ad86c`, not pushed):
  verdict Ready with caveats, 32/32 MAJORs fixed, 0 BLOCKERs. Merged with
  origin/main `acef153` (merge `a2d9988`, fixes `4f25f00`, `9202ee1`,
  `f3a9387`; local HEAD `f3a9387`, not pushed). Last full
  check: `make check` exit 0, 0 warnings, backend pytest 762 passed,
  frontend vitest 210 tests passed, mobile vitest 48 tests passed, Playwright
  smoke tests 8 passed, frontend production build passes.
- **Frontend v3 rebuild (2026-12-10, HEAD `64600f1`):** the Step 11 web screens
  are replaced by 10 v3 screens — Peers, Company report, Market conditions,
  Sources, Search, Assistant, Saved analyses, Documentation, Accounts, Cover —
  with the number-line atlas design (see `specs/frontend-v3/spec.md`). No sample
  data anywhere: screens with no real backend source render "Not available"
  naming the missing source. Mobile keeps its Step 11 screens (D70).
- **SRS Word file v5** is current (FR-1–FR-24, including FR-21 documentation section,
  FR-22 module APIs, FR-23 security, FR-24 error handling, and §3.11 method/architecture/
  code organisation). FR-21–FR-24 and §3.11 wording still need supervisor confirmation.
- **Still open:** (1) Docker is **not verified** — no Docker on this machine; run
  `docker compose up` on a machine with Docker (D64). (2) `docs/source/` was removed —
  if a script or doc still points at it, that is a bug; fix the pointer, do not
  put the files back. (3) The visual field-list cross-check of the database
  tables against SRS Figs 3.6–3.7 is still owed (see `docs/03-design/database.md`).
  (4) The end-of-project session: decide the open items in
  `docs/06-management/pending-decisions.md`, then make the changes for 100%.
- **Missing / undecided:** the 30-company list is unapproved. The primary price
  provider and the LLM provider/model/cost are undecided — do not pick them yourself.
  No production deployment exists (see `docs/07-delivery/deployment.md`).

## 8. Next step

1. End-of-project session: decide the open items in
   `docs/06-management/pending-decisions.md` (per-step D0–D5, D9–D64, review items
   R01–R12, developer findings D-M01–D-M17), then make the changes for 100%.
   Do not start building in the discussion-only side chat without Sohail's
   explicit say-so, and do not push without his explicit yes per push.
2. Verify Docker on a machine with Docker (`docker compose up`, D64).
