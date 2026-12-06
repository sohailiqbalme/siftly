# Documentation — start here

This is the single entry point for the whole project. If you know nothing about this
project, read this file first. After it, you can find anything else from the map in
section 5. Nothing in this folder is a dumping ground: every file here is listed below,
and anything that is not listed was deliberately moved out (see section 6).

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
app — and it is designed to work for any country's market later, starting with the US
and with a small PSX pilot planned.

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

## 5. Map — every document in this repo, and where the rest lives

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
- `decisions/` — Architecture Decision Records, ADR-0001 to ADR-0014. Read these
  before changing a big decision: ADR-0001 universal/market-independent, ADR-0002
  deterministic pipeline, ADR-0003–0005 mobile/voice/Urdu, ADR-0006 LLM provider (open),
  ADR-0007 price provider (open), ADR-0008 login, ADR-0009 BYOK deferred, ADR-0010
  30-company list, ADR-0011 tooling, ADR-0012 charting/test tools (open), ADR-0013
  SDLC iterative-incremental, ADR-0014 modular monolith and by-feature folders.

### `docs/03-design/` — detailed design
- `api.md` — module APIs and the public API (FR-22): versioned, OpenAPI, API keys.
- `database.md` — database design.
- `ui-ux.md` — UX/UI design (wireframes are not in this repo yet — see section 7).
- `coding-standards.md` — file, folder and naming rules in full detail. The rule is:
  **one file, one function** — a file does exactly the one job its name says, nothing
  else. **There is no limit on lines**: a file is split only when it starts doing a
  second job, not when it reaches a number.

### `docs/04-specs/` — the rules the code must follow
- `auth.md` — accounts and login (FR-19).
- `data-sources.md` — SEC EDGAR and price providers, terms and rate limits.
- `evidence.md` — the Evidence record: what every number must carry.
- `formulas.md` — the full formula catalogue: 26 formulas, each with formula, inputs,
  source and a worked example.
- `llm-verification.md` — the claim verifier: how LLM statements are checked.
- `risk-rules.md` — the 8 risk rules, with thresholds in config (provisional).

### `docs/05-quality/` — how we prove it works
- `test-plan.md` — test plan (unit, integration, golden, invariant tests).
- `evaluation-plan.md` — the 50-question evaluation: ≥95% of claims matching evidence,
  verifier catching ≥90% of deliberately wrong figures.
- `security-privacy.md` — security rules (FR-23): threat model, OWASP basics, prompt
  injection, secrets, audit log.

### `docs/06-management/` — running the project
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

### Code (not docs, but where it lives)
- `backend/` — FastAPI backend: `app/modules/` (one folder per module, `api.py` only
  as the public door), `app/core/`, `app/contracts/`, `migrations/`, `tests/`.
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
- **`.github/workflows/ci.yml`:** written and committed locally, but **not on the
  remote** — the token on this machine has no `workflow` scope, so GitHub refuses it.
  Sohail must add it from his Mac or via the GitHub web UI.

## 7. Current state (2026-12-06)

- **Bootstrap Phases 0–8 are complete and pushed** to https://github.com/sohailiqbalme/siftly.git
  (remote head `dd95bbe`, verified). `make check` passes. No feature code is built yet:
  the backend is a skeleton with one health endpoint; the frontend and mobile are shells.
- **SRS Word file v5** is current (FR-1–FR-24, including FR-21 documentation section,
  FR-22 module APIs, FR-23 security, FR-24 error handling, and §3.11 method/architecture/
  code organisation). FR-21–FR-24 and §3.11 wording still need supervisor confirmation.
- **Last change: 2026-12-06 — this docs restructure.** Only the essential structured
  docs remain in the repo (this file was added as the entry point); research notes and
  source binaries were archived out; references to the old `docs/source/` paths were
  fixed. The commit for this change is the current HEAD — see `git log -1` and
  `STATUS.md`. Not pushed yet at the time of writing.
- **Known problems, not fixed yet:** (1) the import-linter rule looks backwards — it
  may forbid the exact import the pipeline needs; test before the first cross-module
  import. (2) A bug in `main.py`: the request ID in the logs and the one in the
  response header are two different IDs. (3) The app subtitle in web and mobile says
  "for US-listed companies" — that breaks the universal rule and needs rewording.
  (4) Docker is **not verified** — no Docker on this machine; run `docker compose up`
  on a machine with Docker. (5) `docs/source/` was removed — if a script or doc still
  points at it, that is a bug; fix the pointer, do not put the files back.
- **Missing:** UX/UI wireframes are not in the SRS or the repo yet (Member 3's work).
  The 30-company list is unapproved. The primary price provider and the LLM
  provider/model/cost are undecided — do not pick them yourself.

## 8. Next step

1. Fix the three bootstrap code problems in section 7, verify each with a test.
2. Verify Docker on a machine with Docker.
3. Build Step 1 per `BOOTSTRAP.md` Section 7 (contracts and canonical model, M2),
   then M1, M3, M4 and so on. LLM, price provider and other supervisor decisions come
   later. Do not start building in the discussion-only side chat without Sohail's
   explicit say-so.
