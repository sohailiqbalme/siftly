# Old Repo Understanding — AI-Based Investment Analysis (AIAD)

**Repo:** https://github.com/sohailiqbalme/AI-Based-Investment-Analysis.git
**Branch / head checked:** `main`, `8bbd291` — "feat: implement core backend API, data foundation pipeline, and frontend application for AIAD platform"
**Size:** 106 MB, 16 commits, ~206 tracked files
**Date checked:** 2026-12-06
**Status:** Understanding only. Nothing was changed, deleted, or pushed in the old repo. Nothing in this report is code to carry over.

**Sohail's ruling (voice call 2026-12-06 18:53 PKT — this shapes the whole report): the FYP is built FROM SCRATCH, NOT from the old repo's parts.** This report is KNOWLEDGE extraction only. It writes down the main and important information from the old repo — ideas, formulas, data models, lessons, what worked, what failed, standards it met or missed — so the new from-scratch build can use that knowledge. No old code, files, or folders carry into the new project. The KEEP list in §7 is knowledge/ideas written in this report only. The DROP list is effectively EVERYTHING in the repo, to be deleted completely later, only on Sohail's explicit say-so after he has seen this report.

**How it was checked:** the repo was cloned read-only to `/tmp/fyp-old-repo` and read in three parts (backend + data, frontend + auth + tests + infra, docs + sources). File paths below are relative to the repo root. Where the three checkers counted differently (test files/functions), the counts are given as approximate — the exact numbers do not change any verdict.

---

## Short answer

The old repo is a serious, well-documented attempt at almost the same idea — but for the **Pakistan Stock Exchange (PSX)**, not the US market, and it is **not finished and not production-ready**. Its deterministic core is genuinely good knowledge: fixed-formula metrics, evidence/provenance for every number, immutable snapshots, and a strict rule that the LLM never does arithmetic and never gives advice. But its agentic half — agents, prompts, claim verification, peer comparison, sector modules — is mostly **empty folders and docstrings**, not working code. Its data comes from unlicensed PSX scraping (accepted as a known risk for academic use only) plus Yahoo Finance as a fallback, which our FYP has already rejected. Login code exists but is **not wired into any API route**, so the API is effectively open. There is no mobile app, no Urdu, no CI, no production frontend build, and thresholds/weights are hard-coded in code.

**Overall verdict: the old repo does NOT satisfy our conditions as-is (see §5). That is exactly why the FYP starts from scratch.** What survives is knowledge, written down in §2 and §7 — not code.

---

## 1. What this repo IS

**One paragraph:** AIAD — "Agentic AI-Based Investment Analysis and Decision Support System for PSX Retail Investors" — is a web app for retail investors analysing companies listed on the Pakistan Stock Exchange. A user searches a PSX company, starts an analysis, and gets deterministic financial metrics, an evidence/provenance view, a 5-dimension assessment score, and a written report with a disclaimer. The design says: deterministic code calculates everything, AI agents only explain validated results, every claim links to evidence, every analysis runs on an immutable snapshot. In reality the deterministic half is largely built and the AI-agent half is largely not built.

**Stack**

| Layer | Technology | Evidence |
|---|---|---|
| Backend | Python 3.11+ (3.11–3.14), FastAPI + Uvicorn, Pydantic v2, SQLAlchemy 2.0, psycopg2 | `backend/pyproject.toml`, `requirements.txt`, `README.md` |
| Database | Supabase PostgreSQL 17 (local CLI or hosted), 3 SQL migrations, row-level security | `supabase/config.toml`, `supabase/migrations/` |
| Frontend | React 18.3 + TypeScript 5.4 (strict) + Vite 5.2, axios, lucide-react, plain CSS, dark theme | `frontend/package.json`, `frontend/vite.config.ts` |
| Data extraction | Firecrawl (PDF extraction), PSX Data Portal scraping, Yahoo Finance fallback | `backend/services/data_foundation/` |
| LLM (declared, not used) | Gemini `gemini-2.0-flash`, temperature 0.2, via LangChain/LangGraph (declared in dependencies, never imported in any backend file) | `backend/config/settings.py`, `.env.example` |
| Tests | pytest + pytest-asyncio, ruff, mypy strict | `pytest.ini`, `backend/pyproject.toml` |
| Infra | Docker (3 services), docker-compose, no CI | `docker/`, `docker-compose.yml` |

**Structure (top level, one line each)**

| Path | What it is |
|---|---|
| `README.md` | Project intro, 6 architecture invariants, local startup, repo tree (overstates reality in places — see §3) |
| `backend/` | Python/FastAPI backend + analytics (79 Python files, ~15,810 lines) |
| `frontend/` | React + TypeScript web app, single-page, ~2,418 lines in `src/` |
| `doc/` | 17 frozen spec documents (PRD, SRS, architecture, database, API, agent, security, phase reports) |
| `prompts/` | 9 folders for agent prompts — all empty except `.gitkeep` headers |
| `tests/` | ~38 Python test files, ~10,359 lines, ~510–559 test functions; 57 MB, mostly real PSX PDF fixtures |
| `supabase/` | Supabase config + 3 migrations (schema, row-level security, share count) |
| `docker/` + `docker-compose.yml` | Dockerfiles (backend, worker, frontend) + 3-service compose stack |
| `agent/Instruction/` | Instruction file for coding agents (`senior-engineer.md`) |
| `.agents/rules/` | Short copy of the universal agent engineering instruction |
| `requirements.txt`, `pytest.ini`, `.env.example`, `.editorconfig` | Pinned dependencies, pytest config, env template, editor rules |

**How it runs (end to end):** Browser → React frontend (port 3000, dev server) → FastAPI backend (`http://localhost:8000`, `/api/v1`) → a 14-stage deterministic pipeline (orchestrator) → data foundation (PSX Data Portal prices + PDF reports, Firecrawl extraction, normalisation, 3-tier validation, SHA-256 provenance) → deterministic metrics (health, growth, cash flow, valuation) → evidence quality + 5-dimension assessment score → deterministic report with a fixed disclaimer → Supabase PostgreSQL (RLS, audit trails, immutable snapshots). A background worker polls PostgreSQL for `QUEUED` analyses and runs the pipeline outside the request. The AI-agent stage is explicitly deferred in the code (`backend/orchestration/pipeline.py:494` — "Phase 4 AI agentic interpretation deferred (fail-closed mode)"), so an analysis today completes with metrics, evidence, assessment, and report, and no AI explanation at all.

**What it does, in plain words:** search a PSX company (e.g. LUCK, MEBL, MCB), press "Analyze", watch a progress stepper, then read 5 tabs — Deterministic Metrics, Financial Statements, Evidence & Provenance, Assessment Scorecard, Research Report. Missing data is shown as "Not Available", never as 0. The scorecard classifies a company as Highly Attractive / Attractive / Neutral / Unattractive / Highly Unattractive / Insufficient Evidence, out of 100, and says plainly this is not a recommendation.

---

## 2. Main and important information for the FYP — ranked (knowledge only)

Nothing below is code to copy. Each item is an idea, a formula, or a lesson, with the file it came from so the new build can re-derive it from scratch. Mapping uses our FYP modules M1–M11 and requirements FR-1–FR-20.

### 1. The deterministic-core boundary — the most important idea in the repo
**What:** the LLM never computes financial arithmetic or ratios; all calculations are deterministic code; agents explain scores, they never assign them; every material claim must trace to validated evidence, and unsubstantiated claims are rejected.
**Where:** `README.md` (invariants AP-001, AP-003, AP-008), `doc/architecture.md`, `doc/phase-3-engineering-specification.md` ("Deterministic code calculates. AI interprets and explains.")
**Maps to:** FYP M3 (analysis engine), M7 (explanation + verification), FR-4/FR-5/FR-6, and the hard rule that the LLM only explains validated results. Keep this boundary exactly — it is the same boundary our FYP already has, and this repo proves it can be built and tested without any LLM at all.

### 2. The provenance spine — raw payload → versioned metric → snapshot → evidence-linked claim
**What:** the raw data payload is kept untouched with a SHA-256 hash and idempotency keys; every calculated metric carries `source_id`, `formula_version`, `input_record_ids`, and `calculation_engine_version`; every analysis runs on a full logical copy (snapshot) of the data; a finding becomes an approved claim only if it has at least one evidence link.
**Where:** `backend/services/data_foundation/sources/protocol.py` (`RawDataPayload`), `backend/services/data_foundation/provenance/tracking.py`, `backend/models/financial.py:57-92` (`FinancialMetric`), `backend/models/evidence.py:29-221` (`Finding`, `Evidence`, `EvidenceLink`, `Claim`), `backend/models/analysis.py:157-187` (`DataSnapshot*` tables), `doc/database-design.md` §§2–3.
**Maps to:** FYP M2 (validation + canonical model), M6 (evidence, provenance, reporting), FR-2, FR-6. This is the strongest reusable *design* in the old repo. The new build should re-derive it from scratch for SEC EDGAR data, not copy the PSX tables.

### 3. The formula set — 25 deterministic formulas with explicit "not available" statuses
**What:** margins, ROE/ROA, current/cash ratio, debt-to-equity/assets, interest coverage, bank metrics (net interest margin, advances-to-deposits), growth (revenue, net income, EPS, assets, equity), operating cash-flow margin, cash flow to debt/equity, asset turnover, P/E, P/B, P/S, dividend yield, free cash flow, EV/EBITDA — all in pure `Decimal` maths with banker's rounding, each result carrying a status: `COMPUTED / INSUFFICIENT_DATA / NOT_APPLICABLE / INVALID_INPUT`, never a guessed number.
**Where:** `backend/calculations/financial_health.py`, `growth.py`, `cash_flow.py`, `valuation.py`, `primitives.py`; exact formulas listed in the backend checker's §4 (e.g. ROE = net income / total equity × 100, `financial_health.py:225`; P/E = close price / EPS, `valuation.py:49`); metric catalog `doc/phase3-1-metric-catalog.md` (28 production metrics, rounding rules, ±2.00% trend band).
**Maps to:** FYP M3, FR-4. Use the formula list as a checklist when writing our own metric catalog — verify each formula against the course/proposal, do not trust this repo's list blindly (see §3: its scoring normalisation is crude).

### 4. Three-tier validation + fail-closed fallback
**What:** validation in three tiers — structural, domain (e.g. high ≥ low, no future dates), data-quality — with a 7-day price-staleness limit; fallback data must pass identical normalisation and validation, must never substitute a different company or period, and must never fabricate numbers; failures are recorded, never silent.
**Where:** `backend/services/data_foundation/validation/validator.py` (461 lines), `backend/services/data_foundation/resilience/fallback.py`, `resilience/rate_limiter.py`, `resilience/failure_handler.py`.
**Maps to:** FYP M2, FR-2. Keep the *idea* (fail-closed, same validation for fallback, recorded failures). Do not copy the PSX-specific checks.

### 5. Deterministic assessment scoring with honest labels
**What:** a 5-dimension weighted composite (25% Financial Health, 20% Growth, 20% Valuation, 20% Risk, 15% Evidence Consistency); a dimension with zero computed metrics scores `None` and makes the whole composite `None` (no fake score); classification bands ≥80 / ≥60 / ≥40 / ≥20 / <20 plus Insufficient Evidence, labelled explicitly as "analytical tiers — NOT investment recommendations"; a fixed immutable disclaimer in every report.
**Where:** `backend/assessment/inputs.py`, `backend/reports/generator.py:27-31` (disclaimer text), `README.md` invariant AP-008.
**Maps to:** FYP M4 (risk), M5 (peers), M6 (reporting), FR-5/FR-6. Note the weakness (§3): the metric normalisation that feeds this score is crude (clamp raw value to 0–100), and Risk reuses financial-health results instead of having its own metrics — the new build must do both properly.

### 6. The data-source adapter shape — protocol + reliability tiers
**What:** every data source implements a common protocol (`source_name`, `source_type`, `reliability_level` HIGH/MODERATE/LOW/UNVERIFIED, fetch methods), raw payloads are carried untouched, and adapters are separated from normalisation, validation, and storage.
**Where:** `backend/services/data_foundation/sources/protocol.py`, `doc/phase-2-2b-adapter-contract.md`.
**Maps to:** FYP M1 (acquisition), FR-1. This shape is exactly what our market-independent adapter needs — but for SEC EDGAR + a licensed price provider, not for PSX DPS/Yahoo. The PSX endpoints, ticker suffixes, PKR currency, PKT calendar, and PSX HTML shapes inside the adapters are what must NOT be copied.

### 7. Evidence-quality tiers + contradiction (divergence) pattern
**What:** evidence quality as a deterministic tier from the fraction of required metrics computed (HIGH ≥80%, MODERATE ≥50% in code; 85/65/40 bands in the metric catalog — note the two disagree, see §3); a contradiction must reference exactly two findings, severity is capped by the weaker finding's confidence, and period-mismatch findings must not be flagged without noting the mismatch.
**Where:** `backend/evidence/quality.py:36-37`, `doc/phase3-1-metric-catalog.md`, `doc/SRS.md` FR-CON-001–008, `doc/agent-specification.md` §6, `backend/models/evidence.py` (`Contradiction` table).
**Maps to:** FYP M4 (risk + divergence), FR-5. Keep the "exactly two findings + period-mismatch guard + severity capped by weaker evidence" pattern as an idea for our divergence handling.

### 8. Auth pattern (idea only) — Supabase Auth JWT + profile + roles + ownership
**What:** Supabase Auth holds passwords (never in app tables); the app keeps a `user_profile` linked by `auth.users(id)` with roles `retail_investor` / `analyst` / `admin`; ownership rule — retail investors see only their own analyses, analysts/admins see all; RLS enabled on every table with own-row policies.
**Where:** `backend/api/auth.py`, `backend/models/auth.py`, `backend/schemas/auth.py`, `supabase/migrations/20260914000001_initial_schema.sql:37-47`, `20260914000002_row_level_security.sql`.
**Maps to:** FYP M11 (accounts + login), FR-19. Keep the *pattern* only. The implementation is broken (§3: auth is not wired into any route; `is_active`/`full_name` mismatches silently disable the check), and our FR-19 needs more (logout, reset, verification, delete, httpOnly cookies) — see the senior-thesis gap check.

### 9. Test ideas worth remembering
**What:** test real PDFs, not only synthetic data (real LUCK/MEBL annual reports as fixtures); keep a security-boundary test that scans the repo for leaked secrets and forbidden imports; test RBAC/ownership rules directly; keep an AST test that forbids ticker-specific branching in the normaliser/validator (proves universality); prove the pipeline on real filings with a validation matrix (document IDs, SHA-256, PASS/READY per company).
**Where:** `tests/unit/test_luck_real_pdf_extraction.py`, `test_mebl_real_pdf_extraction.py`, `test_real_source_extraction.py`, `tests/security/test_security_boundaries.py`, `tests/unit/test_modularity_invariants.py`, `doc/phase3-real-source-validation-matrix.md`, `doc/phase3-0-real-source-reliability-report.md`.
**Maps to:** FYP M10 (testing + evaluation), FR-10. Note the gap: their agent/e2e/ui test folders are empty (§3) — the new build must actually fill those.

### 10. Docs-first discipline (idea only)
**What:** "DO NOT IMPLEMENT FIRST. READ AND RECONCILE FIRST." Official docs define what the system must be; code is not authoritative when it conflicts with docs; contradictions get a register and a fix, not a silent choice; an independent closure audit re-verifies gates and can find defects the closure claim missed (it found 3 real ones).
**Where:** `doc/universal-agent-engineering-instruction.md`, `.agents/rules/universal-agent-engineering-instruction.md`, `doc/phase3-independent-closure-audit.md`.
**Maps to:** the whole FYP build process (BOOTSTRAP v2 workflow). Copy the *spirit* in fresh words for our project — do not carry the file over.

### 11. Small useful ideas
- One-screen flow: search → run → progress stepper → 5 result tabs, plus a "Recent Runs" quick bar (`frontend/src/App.tsx`, `frontend/src/components/`).
- Missing data shown as "Not Available", never 0 (`README.md`).
- 3-service shape: API + background worker + web, backend running as a non-root user (`docker-compose.yml`, `docker/Dockerfile.backend`).
- Honest disclaimer wording: "AIAD enforces research decision support; zero subjective trading recommendations" (`frontend/src/components/AssessmentView.tsx`).
- Cost caps as config: max agent runs, token caps, cost cap per analysis, max run time (`backend/config/settings.py`, `.env.example`).
- The 14-stage pipeline with a state machine (QUEUED → … → COMPLETED/FAILED) and a polling worker outside the request lifecycle (`backend/orchestration/pipeline.py`, `backend/workers/analysis_worker.py`).

---

## 3. What is NOT reusable / must NOT be copied

These are the parts that fail our conditions. The new from-scratch build must do the opposite of each one. (Knowledge only — nothing here is carried over anyway.)

### 3.1 Wrong market, wrong data sources — the biggest non-reusable part
- **PSX-only by design.** `README.md`, `doc/SRS.md` §1.2/§3.1: "The system will focus exclusively on companies listed on the Pakistan Stock Exchange." Out of scope: forex, crypto, international equities. Currency PKR, timezone PKT, PSX trading calendar. Our FYP is US-first, PSX later via adapter — the opposite order.
- **No SEC EDGAR, no Tiingo, no Twelve Data anywhere** (searched: zero hits). Our FYP's fundamentals come from SEC EDGAR.
- **Yahoo Finance as the price fallback — rejected for our FYP.** `backend/services/data_foundation/sources/yahoo_adapter.py` (`https://query1.finance.yahoo.com/v8/finance/chart`, tickers mapped to `.KA`), with a spoofed Chrome User-Agent. Our rules: Yahoo is rejected, do not use it.
- **Unlicensed PSX scraping, accepted as a known risk.** `doc/SRS.md:1789`, `doc/PRD.md:277`, `doc/security.md` §13: PSX terms restrict automated retrieval without a separate licence; the project proceeds on "documented risk-acceptance" for academic use, with a release-blocking condition for any production launch. Our FYP must start with a licensed price source and a real SEC-style User-Agent policy instead.
- **Hard-coded year 2024 everywhere.** `backend/orchestration/pipeline.py` uses `target_period = "2024"` (line 196), `period="2024"` (lines 478, 519), `fiscal_year=2024` (lines 263, 293). Worse: `backend/services/data_foundation/sources/financial_adapter.py:169-186` falls back to fake-looking `doc-{ticker}-2024-annual` documents with filing date `2024-10-15` when live discovery fails — fabricated fallback records, which would create provenance pointing at URLs that do not exist. Never do this.

### 3.2 The agentic half is mostly empty — do not believe the docs' claims about it
- `backend/agents/` — stub, only a 6-line docstring promising 9 agents. No agent code.
- `backend/peer_selection/` — stub, 5-line docstring. No peer-selection code.
- `backend/sector_modules/` — stub, 5-line docstring (Banking, Cement, Oil & Gas, Fertilizer, Technology promised). None exist.
- `backend/tools/` — stub, 5-line docstring ("Approved Tool Layer"). No tool code.
- `backend/valuation/` — re-export only, 28 lines, no separate valuation engine.
- `prompts/` — all 9 folders empty except `.gitkeep` headers. No prompt text exists to version, although the API hard-codes `prompt_version="1.0"` (`backend/api/routers/analyses.py:136`).
- LangChain/LangGraph are declared as dependencies but **never imported in any backend file**. `backend/orchestration/__init__.py` claims LangGraph and contains no LangGraph code.
- **No claim verifier exists as code.** Only the `Claim` table (status/rejection_reason) and `Contradiction` table exist as schema; no verification function was found.
- **Lesson:** do not declare agents, prompts, or tools until they exist, and do not let docs claim features the code does not have. Our bootstrap already guards this (spec before code, `make check`).

### 3.3 Auth exists on paper, is not enforced, and is buggy
- `backend/api/auth.py` has JWT decode, role guards, and ownership checks — but `backend/api/routers/analyses.py` and `companies.py` use only `Depends(get_db)` on every endpoint. Neither imports `get_current_user`, `require_role`, or `verify_analysis_ownership`. **The API is effectively open.**
- Bug: `auth.py` checks `profile.is_active`, but `is_active` does not exist on `UserProfile` (`backend/models/auth.py`: only id, email, name, role) or in the migration. The check raises an attribute error, swallowed by a broad `except Exception` ("UserProfile lookup bypassed") — so the profile lookup silently does nothing. `backend/schemas/auth.py` `UserProfileRead` also expects `full_name` and `is_active`, which the model/migration do not have.
- No login/registration UI at all in the frontend; no logout, password reset, email verification, or registration endpoints in the backend (only Supabase defaults in `supabase/config.toml`: signup enabled, JWT expiry 3600 s, minimum password length 6, confirmations disabled). The API spec (`doc/api-specification.md`) describes register/login/refresh/logout endpoints with 15-minute access tokens and 7-day refresh tokens — **the code does not implement them**. Docs-vs-code gap.
- No password hashing in the repo (correct by design — Supabase Auth hashes — but there is no local fallback, and our FR-19 needs its own hashing decision).
- **Lesson for FR-19:** auth helpers no route uses are the same as no auth; model, schema, and migration must agree exactly; and auth must be tested on live routes (a request without a token must actually be rejected), not only on helper functions in isolation.

### 3.4 Thresholds and weights hard-coded in code, not config
- Assessment weights 25/20/20/20/15 as `Decimal` constants, `backend/assessment/inputs.py:46-50`, with an `assert` they sum to 1.00 — docstring says "Frozen … must not change without explicit architectural review". Evidence tiers HIGH ≥80% / MODERATE ≥50% (`backend/evidence/quality.py:36-37`); trend "stable" band ±2.00% (`backend/calculations/primitives.py:44`); price staleness 7 days; rate-limit pacing 0.5 s. `backend/config/settings.py` holds only runtime/env values — **no thresholds, weights, or bands are configurable**. Our AGENTS.md rule 10 forbids this: thresholds, weights, and model names live in config files, not in code.
- Dead config: the `PSX_DATA_*` variables in `.env.example` have no matching fields in `settings.py` and are read by nothing; `VITE_SUPABASE_URL` / `VITE_SUPABASE_ANON_KEY` are in `.env.example` but the frontend has no Supabase client and never reads them.
- Two dependency lists drift: `requirements.txt` does not match `backend/pyproject.toml` — it is missing langgraph, langchain, langchain-google-genai, pandas, numpy, uvicorn, tenacity, python-multipart. One source of truth only, in the new build.

### 3.5 Crude scoring normalisation + Risk with no own metrics
- The default metric normalisation (`backend/assessment/inputs.py`, `_default_score`, ~lines 262-274) just clamps the raw value into [0, 100] — a ROE of 45% scores 45 and a P/E of 12 scores 12, with no per-metric scale. The pipeline calls `calculate_assessment_inputs` without passing any metric-specific score function, so this crude default is what actually runs.
- The Risk dimension reuses the financial-health results (`risk_metrics=fh_results`, `pipeline.py`) — no separate risk metrics exist.
- Evidence-quality bands disagree between code (HIGH ≥80% / MODERATE ≥50%) and the metric catalog (HIGH 85–100, MODERATE 65–84.99, LOW 40–64.99, INSUFFICIENT <40). Docs and code disagreeing is exactly what our docs-first rule must prevent.

### 3.6 Modularity is claimed, not achieved
- One 641-line orchestrator (`backend/orchestration/pipeline.py`) imports the assessment, calculations, evidence, models, reports, repositories, ingestion, normalisation, and adapters directly — a single central coupler. One exception anywhere aborts the whole analysis (`_fail_analysis` marks it FAILED; no per-stage partial result). This **fails our fault-isolation rule**: a broken module must not take the whole system down.
- Good parts to remember as ideas: calculations are pure (no DB, no HTTP); data sources hide behind protocols; repositories separate DB access; the worker isolates jobs from each other (one failed job is logged, polling continues); fallback is fail-closed. But the whole is not fault-isolated.

### 3.7 Frontend and infra gaps
- Single page only: `frontend/src/pages/` contains only a `.gitkeep` — empty, although `README.md` claims pages for Dashboard / Search / Analysis / Report. No routing, no separate pages, although `react-router-dom` is installed.
- Dead dependencies installed but never imported: `react-router-dom`, `recharts`, `@tanstack/react-query` — no routing, no charts, no React Query usage.
- No responsive design: no `@media` queries in `frontend/src/index.css`.
- Frontend health check calls the wrong path: `frontend/src/components/Navbar.tsx` polls `/api/health`, which does not exist; the backend only defines `/health` (`backend/api/main.py`). The "Supabase Core DB: Online/Disconnected" badge would never report Online.
- Vite config says dev port 3000; `README.md` says the dashboard is at `http://localhost:5173`. They disagree.
- Frontend Dockerfile runs `npm run dev` (Vite dev server) — no production build, no `vite build`, no nginx/static serving. This is a dev stack, not a production deployment. No `healthcheck:` anywhere in compose or Dockerfiles. No database service in compose (expects external Supabase).
- **No CI at all.** No `.github/` folder, no workflow files.
- No structured logging (only `logging.basicConfig`), no Sentry, no metrics, no alerting, no backup/restore docs or scripts, no monitoring of any kind.
- Frontend lint script calls `eslint`, but eslint is not installed (not in `devDependencies`, no eslint config file anywhere) — the lint script cannot run. No Prettier config.
- `README.md` overstates reality: it describes `pages/`, `ui/` and `e2e/` tests, and a port-5173 dashboard that do not exist. `tests/agents/`, `tests/e2e/`, `tests/ui/` are empty except `.gitkeep` — despite the README describing them as agent schema/hallucination checks, frontend rendering tests, and full-lifecycle e2e tests. Empty test folders described as if they exist are worse than no folders.
- No coverage gate: `pytest-cov` is only an optional dev dependency; no coverage config, no threshold, no `--cov` flag in `pytest.ini`.
- Branding is AI-heavy in words ("AIAD", "Agentic Investment Analysis & Decision Support", badge "PSX Core Runtime") although no AI icons are used (plain Lucide icons only). Our rule bans AI branding in the UI, words included.
- Doc version drift: the independent audit cites `doc/database-design.md` v1.2 and agent/API specs v1.2, while the files in the repo are v1.1; the assessment taxonomy drifted (5 tiers → 6 bands) and only the audit caught it.

---

## 4. What is missing in this old repo compared with the FYP scope

| FYP item | Old repo state |
|---|---|
| US market first, PSX later via adapter (FR-5, market-independent) | **Missing — opposite.** PSX-only by design; no US market, no SEC EDGAR, no adapter for another market. |
| SEC EDGAR for filings/fundamentals | **Missing entirely.** Zero hits for EDGAR/Tiingo/Twelve Data. |
| Licensed price provider (primary TBD, Tiingo backup only) | **Missing.** PSX scraping on accepted risk + Yahoo fallback; no licensed source. |
| Mobile app, React Native, same backend (FR-15) | **Missing entirely.** No mobile code anywhere (searched: React Native, Flutter, Kotlin, Swift, Android, iOS, Capacitor, Expo — no matches). Web only. |
| Voice in the assistant (FR-16) | **Missing entirely.** No voice code, no assistant at all (agents unbuilt). |
| English + Urdu, Urdu RTL, i18n (FR-17) | **Missing entirely.** No i18n library, no Urdu text, no RTL, no locale files. Every user-visible string is hard-coded English inline in components. |
| No AI icons / AI branding (FR-18) | **Partial.** No AI icons (Lucide only) — passes the icon check — but branding words are AI-heavy ("AIAD", "Agentic"). |
| Login / accounts, secure, complete (FR-19, M11) | **Partial and broken.** JWT + roles + profile exist as code, but no login screen, no registration/logout/reset/verification/delete, auth not enforced on any route, model/schema mismatch silently disables the check. |
| Public cover / landing page, no login needed (FR-20, LATER) | **Missing entirely.** No landing/info page; the app is one analysis screen. |
| Evidence / provenance for every number (M6) | **Partial.** Schema + raw records + hashes are strong; but claim/evidence rows are never written by the pipeline, and evidence is built for a hard-coded 2024. |
| Claim verifier (M7) | **Missing entirely.** Only tables exist; no verification function. |
| LLM only explains validated results (M7/M8) | **Missing entirely.** No agents, no prompts, no LLM call in the pipeline (Phase 4 deferred, fail-closed). |
| Peer comparison, median/range, no ranking, no "best company" (M5, FR-7) | **Missing entirely.** Peer selection is a stub; no median, range, ranking, or comparison logic; only empty `peer_company_ids` tables. |
| Risk rules, at least 8 (M4) | **Partial.** 7 risk rules in docs (FR-RISK-001–007) + 3 risk metrics in the catalog, but Risk has no own metrics in code (reuses financial-health results). Our FYP needs at least 8 rules as code. |
| Divergence detection (M4) | **Partial (idea only).** 8 contradiction rules in docs (FR-CON-001–008) + `Contradiction` table, but no detection code runs. |
| NFR targets with numbers (NFR-1–NFR-9 provisional) | **Missing.** NFRs in `doc/SRS.md` §13 are qualitative statements with almost no numbers ("practical interactive response time", no seconds). Evaluation has measures but no thresholds. |
| 30 companies / 5 sectors (O2) | **Missing.** Curated universe is 6 companies, 2 sectors (LUCK, DGKC, MLCF, MEBL, MCB, HBL); validation extended to 11 companies for extraction only. |
| 50-question evaluation, ≥95% claims matching, verifier ≥90% (NFR-3) | **Missing.** No question set, no accuracy targets; acceptance criteria AC-001–AC-020 are capability statements with no pass percentages. |
| Production-ready: CI, prod build, healthcheck, monitoring, backups | **Missing.** No CI, no prod frontend build, no healthcheck, no monitoring, no backups, no staging/prod. |
| LICENSE file + per-provider data licence notes | **Missing.** No LICENSE file at repo root; no third-party licence notes; data licence warning exists only as the PSX risk-acceptance text. |
| Universal modularity + fault isolation | **Partial.** Clean layers and protocols, but one central orchestrator couples everything and one failure kills the whole analysis. |

---

## 5. Conditions check — does the old repo satisfy our conditions?

One verdict per condition, with file-path evidence. PASS means met as-is. PARTIAL means partly met, with named gaps. FAIL means not met.

| # | Condition | Verdict | Evidence |
|---|---|---|---|
| 1 | Universal / market-independent (US first, other markets via adapter, no hard-coded market) | **FAIL** | Core maths is generic (Decimal, no ticker branches; AST test `tests/unit/test_modularity_invariants.py`), and the `MarketDataSource` protocol shape is market-independent — but everything is PSX-shaped in fact: DPS/Yahoo `.KA` adapters, PKR units, PSX label map in `normalizer.py`, PKT calendar, hard-coded `period="2024"`. The market is PSX-only by design (`doc/SRS.md` §1.2). |
| 2 | Modular with fault isolation (one module broken/empty must not break the rest; clear interfaces) | **PARTIAL** | Clean layers, protocols, repositories, fail-closed fallback. But one 641-line orchestrator (`backend/orchestration/pipeline.py`) couples everything; 4 subsystems are empty stubs; one exception aborts the whole analysis (`_fail_analysis`). No per-stage partial result. |
| 3 | Production-ready / industry standard (not a side project: tests, CI, linting, docs, deployment, security) | **FAIL** | Agents, peers, sector modules, tools, prompts all empty; `requirements.txt` drifts from `pyproject.toml`; hard-coded 2024 + fabricated fallback documents; no CI; no production frontend build; no healthcheck; no monitoring; no backups. Docs are strong, code is not finished. |
| 4 | Deterministic core (metrics/risk by fixed formulas, not model guesses) | **PASS** | All maths in `backend/calculations/` is pure `Decimal` with versioned results (`MetricCalculationResult`); LLM is excluded from maths by design and absent in fact; no DCF/price-prediction code anywhere. |
| 5 | Evidence / provenance for every number shown | **PARTIAL** | Schema + raw-record + SHA-256 + `input_record_ids` design is strong (`backend/models/financial.py:57`, `provenance/tracking.py`); but claim/evidence rows are never written by the pipeline, and evidence is built for a hard-coded 2024. |
| 6 | LLM only explains validated results + claim verification (or: no LLM inventing numbers) | **FAIL** | No agents, no prompts, no verifier; the "explain" half does not run either (Phase 4 deferred, `pipeline.py:494`). The no-invention half passes vacuously (there is no LLM), the explain + verify half is unbuilt. |
| 7 | No buy/sell/hold advice, no price prediction, no trading | **PASS** | Explicit bans repeated: `README.md:23` (AP-010/INV-008), `backend/assessment/inputs.py:28` ("Zero buy/sell/hold logic"), fixed disclaimer in `backend/reports/generator.py:27-31`, `doc/PRD.md:228`. No price-target, forecast, or trade code found. Caution: the labels HIGHLY_ATTRACTIVE / ATTRACTIVE read like advice to a non-technical user even though the code says they are not. |
| 8 | No AI icons / AI branding in the UI | **PARTIAL** | No AI icons — icons are plain Lucide (`frontend/src/components/`). But branding words are AI-heavy: "AIAD", "Agentic Investment Analysis & Decision Support", badge "PSX Core Runtime" (`frontend/src/components/Navbar.tsx`). Passes the icon check, fails the branding check. |
| 9 | i18n — user-visible text through translation, no hard-coded strings (English + Urdu, RTL) | **FAIL** | Zero Urdu/RTL/i18n hits in backend or frontend source. No i18n library, no locale files. Every user-visible string is hard-coded English inline in components (e.g. `frontend/src/components/CompanySearch.tsx`, `AssessmentView.tsx`). |
| 10 | Mobile + web (same backend, same verified results) | **FAIL** | Single FastAPI backend (`backend/api/main.py`, `/api/v1`) exists, so the "same backend" half is possible — but there is no mobile app at all in the repo, and the frontend is web-only. |
| 11 | Login / accounts with secure password storage, roles, logout, reset (FR-19 scope) | **PARTIAL** | Supabase Auth JWT (HS256, `backend/api/auth.py`), roles `retail_investor`/`analyst`/`admin`, `user_profile` linked by `auth.users(id)`, RLS own-row policies. But: auth not enforced on any route; no login screen; no logout/reset/verification/delete; `is_active`/`full_name` model-schema mismatch silently disables the check; no password hashing in the repo (Supabase Auth only). |
| 12 | No secrets in Git, config-based thresholds/weights/model names | **PARTIAL** | No secrets in Git: no `.env` file, `.gitignore` excludes `.env`, pattern scan found no real key shapes; `.env.example` is placeholders only. But thresholds/weights are NOT config-based: all weights/bands/thresholds are hard-coded constants in code (§3.4). (Caveat: `backend/config/settings.py` ships weak placeholder defaults for Supabase keys/JWT secret and `DEBUG=true` by default — safe only if `.env` always overrides them.) |
| 13 | Peer comparison with median/range, no ranking, no "best company" | **FAIL** | No peer code at all (`backend/peer_selection/` is a stub; nothing ever fills `PeerSet`/`DataSnapshotPeerSet`). Nothing to rank, but also no comparison feature. The "no ranking" half is met vacuously; the feature is unbuilt. |
| 14 | Data-source terms / rate limits respected (SEC EDGAR User-Agent, licensed price source — not Yahoo) | **FAIL** | PSX scraping proceeds on documented risk-acceptance (`doc/SRS.md:1789`, `doc/security.md` §13); Yahoo is an unlicensed fallback with a spoofed Chrome User-Agent (`yahoo_adapter.py:34-37`); no SEC EDGAR; no licensed price source; no Tiingo; PSX rate-limit env vars in `.env.example` are read by nothing. Rate-limit *handling* code itself is good (0.5 s pacing, exponential backoff, 429/502/503/504 retryable — `resilience/rate_limiter.py`), but it serves unlicensed sources. |

**Score: 2 PASS, 4 PARTIAL, 8 FAIL.**

**Overall verdict: NO — the old repo does not satisfy our conditions as-is.** It passes the two easiest conditions (deterministic core, no advice) and partly meets four more, but fails eight, including the load-bearing ones: market-independence, production-readiness, LLM explain + verify, i18n, mobile, peer comparison, config-based thresholds, and licensed data sources.

**What would have to change for it to satisfy them:** in practice, everything — replace the PSX/Yahoo data layer with SEC EDGAR + a licensed price provider; rebuild the market layer as a true adapter; build the entire agentic half (agents, prompts, tools, claim verifier) from nothing; build peer comparison, sector modules, mobile, Urdu/RTL, and login properly; wire auth into every route and fix the model/schema mismatch; move all thresholds/weights into config; add CI, a production frontend build, healthchecks, monitoring, and backups; fix the hard-coded 2024 and the fabricated fallback documents; reconcile docs with code (versions, ports, empty folders). That is a rewrite, not a repair — which is why Sohail's ruling is to build the FYP from scratch and keep only the knowledge in §2.

---

## 6. KEEP / DROP verdicts — per folder and important file

**Rule applied (Sohail, voice call 2026-12-06):** the FYP is built from scratch. KEEP means *knowledge/ideas to remember, written in this report* — never code or files carried over. DROP means *delete the file/folder completely* when Sohail later says so. Under that rule, every file and folder in the repo is DROP as code, because no old project things remain in the new project. The verdicts below say that plainly, folder by folder, and name the knowledge (if any) that is kept in this report instead.

| Path | Verdict (code) | Knowledge kept in this report (§2 item) |
|---|---|---|
| `README.md` | **DROP** | §2.1 boundary invariants; §2.11 small ideas (disclaimer wording, "Not Available") |
| `backend/` (whole folder) | **DROP** | §2.1–2.8, 2.11 (ideas only) |
| `backend/agents/` | **DROP** | None — empty stub; lesson in §3.2 (do not declare what does not exist) |
| `backend/api/` | **DROP** | §2.8 auth pattern (idea only); §3.3 auth lessons |
| `backend/assessment/` | **DROP** | §2.5 scoring idea (weights as an idea; crude normalisation is a warning, §3.5) |
| `backend/calculations/` | **DROP** | §2.3 formula set (checklist only — re-verify each formula) |
| `backend/config/` | **DROP** | §2.6 adapter-shape idea; §2.11 cost caps as config (idea); dead-config warning §3.4 |
| `backend/evidence/` | **DROP** | §2.7 evidence-quality tier idea |
| `backend/models/` | **DROP** | §2.2 provenance spine (schema idea) |
| `backend/orchestration/` | **DROP** | §2.11 pipeline-shape idea (14 stages + state machine); §3.6 central-coupler warning |
| `backend/peer_selection/` | **DROP** | None — empty stub; peer feature must be built new |
| `backend/reports/` | **DROP** | §2.5 fixed-disclaimer idea |
| `backend/repositories/` | **DROP** | §2.6 layer-separation idea |
| `backend/schemas/` | **DROP** | §2.2 canonical-contracts idea (`extra="forbid"`, quality states) |
| `backend/sector_modules/` | **DROP** | None — empty stub |
| `backend/services/` (incl. `data_foundation/`) | **DROP** | §2.2 provenance idea; §2.4 validation + fail-closed fallback idea; §2.6 adapter protocol idea; §3.1 data-source warnings |
| `backend/tools/` | **DROP** | None — empty stub |
| `backend/valuation/` | **DROP** | §2.3 (valuation formulas are in `calculations/valuation.py`, not here) |
| `backend/workers/` | **DROP** | §2.11 polling-worker idea |
| `frontend/` (whole folder) | **DROP** | §2.11 one-screen flow + Recent Runs idea; §3.7 frontend lessons |
| `doc/` (whole folder) | **DROP** | §2.10 docs-first discipline; §2.3 metric catalog idea; §2.7 contradiction pattern; §2.9 test ideas; §3 data-source licence lesson |
| `prompts/` (whole folder) | **DROP** | None — all empty; lesson in §3.2 |
| `tests/` (whole folder) | **DROP** | §2.9 test ideas (real PDFs, security-boundary test, AST universality test, validation matrix) |
| `supabase/` (whole folder) | **DROP** | §2.8 RLS-on-every-table + own-row policy idea; §2.2 snapshot-table idea |
| `docker/` + `docker-compose.yml` | **DROP** | §2.11 3-service shape + non-root user idea |
| `agent/Instruction/` + `.agents/rules/` | **DROP** | §2.10 "read docs first, never trust code over docs" idea |
| `requirements.txt`, `pytest.ini`, `.env.example`, `.editorconfig` | **DROP** | §2.11 cost-cap config idea; §3.4 one-source-of-truth warning |

### Final KEEP list (knowledge only — written in this report, nothing else)
1. The deterministic-core boundary — LLM never calculates, only explains validated results (§2.1).
2. The provenance spine — raw payload → versioned metric → immutable snapshot → evidence-linked claim (§2.2).
3. The formula set as a checklist, with NOT_APPLICABLE / INVALID_INPUT / INSUFFICIENT_DATA statuses (§2.3).
4. Three-tier validation + fail-closed fallback (§2.4).
5. Deterministic assessment scoring with honest, non-advice labels + fixed disclaimer (§2.5).
6. The data-source adapter protocol + reliability tiers (§2.6).
7. Evidence-quality tiers + the exactly-two-findings contradiction pattern (§2.7).
8. The Supabase Auth JWT + profile + roles + ownership *pattern* (§2.8) — implementation must be rebuilt and fixed.
9. Test ideas: real PDFs, security-boundary test, AST universality test, validation matrix (§2.9).
10. Docs-first discipline with an authority hierarchy + independent closure audit (§2.10).
11. Small ideas: one-screen flow + Recent Runs, "Not Available" never 0, 3-service shape, cost caps in config, 14-stage pipeline with a polling worker (§2.11).
12. The warnings: unlicensed scraping is release-blocking; never hard-code a year or fabricate fallback documents; one dependency source of truth; do not declare what does not exist; thresholds in config, not code (§3).

### Final DROP list (everything — delete completely, only on Sohail's say-so)
**All files and folders in the repo, with no exceptions:** `README.md`, `backend/` (all subfolders and files), `frontend/` (all), `doc/` (all), `prompts/` (all), `tests/` (all, including the 57 MB of PSX PDF fixtures), `supabase/` (all), `docker/` + `docker-compose.yml`, `agent/` + `.agents/`, `requirements.txt`, `pytest.ini`, `.env.example`, `.editorconfig`, `.gitattributes`, `.gitignore`, and every other file at the root. After deletion, the repo holds only the main new scratch things: the bootstrap and the new FYP build. **Nothing is deleted now.** Deletion happens later, only when Sohail says so after seeing this report.

---

## 7. Save before delete — what must be preserved

Nothing is preserved by moving files — the new project is from scratch, so no old file is copied into it. What is preserved is **written down in this report** (§2 and §6), and the items below are the exact things to check are in the report before any deletion. If any item below is missing from the report, do not delete yet.

| # | Preserve (as knowledge in this report) | Where it is recorded |
|---|---|---|
| 1 | The 6 architecture invariants (deterministic truth, tool-mediated AI, evidence-backed claims, immutable snapshots, deterministic scoring, no investment instructions) | §1, §2.1 |
| 2 | The 25-formula list with statuses (margins, ROE/ROA, ratios, growth, cash flow, P/E, P/B, P/S, dividend yield, FCF, EV/EBITDA) | §2.3 (+ backend checker's §4 table) |
| 3 | The provenance spine design (raw payload, SHA-256, formula version, input record IDs, snapshot copies, evidence-linked claims) | §2.2 |
| 4 | The 3-tier validation + fail-closed fallback rules | §2.4 |
| 5 | The 5-dimension weights (25/20/20/20/15) and 6-band classification, labelled not-recommendations | §2.5 |
| 6 | The adapter protocol + reliability tiers | §2.6 |
| 7 | The contradiction pattern (exactly two findings, severity capped by weaker evidence, period-mismatch guard) | §2.7 |
| 8 | The auth pattern (Supabase Auth + profile + 3 roles + ownership + RLS) and its failures | §2.8, §3.3 |
| 9 | The test ideas (real PDFs, security-boundary scan, AST universality test, validation matrix) | §2.9 |
| 10 | The docs-first rule + authority hierarchy + independent audit pattern | §2.10 |
| 11 | The data-source lesson: PSX terms risk-acceptance is release-blocking for production; Yahoo is unlicensed; a licensed price source + real User-Agent policy are required from day one | §3.1, §5 condition 14 |
| 12 | The warnings list: hard-coded 2024, fabricated fallback documents, dependency drift, empty folders described as features, crude clamp normalisation, Risk with no own metrics, central orchestrator, docs-vs-code drift | §3 |
| 13 | The repo identity itself: URL, branch `main`, head `8bbd291`, 16 commits, 106 MB — so the deleted history can be identified later if ever needed | Header of this report |
| 14 | The 30-table database design idea (source, raw record, financial statement/metric, stock price, valuation, peer set, analysis, snapshots, prompt version, agent run, finding, evidence, claim, signal, contradiction, risk, assessment, report) — as a design checklist, not as SQL to copy | §2.2, docs checker's §6 |

---

## 8. Open questions for Sohail

1. **The old repo is PSX-only — do you want any PSX-specific knowledge kept beyond what is in §2?** For example the PSX label map ("turnover" → revenue), the SBP banking statement layout, or the cement/banking sector metrics — or should all PSX specifics be dropped with the repo?
2. **The 57 MB of test fixtures (real LUCK/MEBL annual-report PDFs)** — they are PSX PDFs, not US filings. Drop them with everything else, or keep a copy outside the repo as examples of "real filing" test practice?
3. **The 25% / 20% / 20% / 20% / 15% assessment weights** — they are the old repo's frozen weights. Should the new FYP use the same split as a starting point, or decide its own weights from the course/proposal?
4. **The 6-band classification labels** (Highly Attractive … Insufficient Evidence) — keep these words for our scorecard, or choose different ones? They read like advice to a non-technical user even though the code says they are not.
5. **Supabase Auth vs our own login (FR-19):** the old repo used Supabase Auth (passwords in `auth.users`). Our FR-19 as written in the SRS expects our own login design. Which one should the new build use — Supabase Auth, or our own?
6. **Firecrawl for PDF extraction:** the old repo used Firecrawl (paid API) to extract numbers from PDFs, treating its output as untrusted candidate data. Our FYP uses SEC EDGAR XBRL (structured data, no extraction needed). Confirm: no Firecrawl in the new build?
7. **Were there any credentials, API keys, or Supabase projects tied to this repo** that need revoking/rotating after deletion (e.g. a Firecrawl key, a Supabase project, an LLM key)? No real secrets were found in the repo itself (§5 condition 12), but keys may exist outside it.
8. **Who else, if anyone, has access to this repo** (collaborators, the group, the supervisor)? Deleting everything affects them too — confirm before the delete step.
9. **The old repo's docs (SRS/PRD/architecture, ~10,000 lines)** — they are PSX-shaped, but their *structure* (PRD → SRS → architecture → DB → API → agent → security) is the docs-first pattern in §2.10. Is that structure worth mirroring in our FYP docs, or is our senior-thesis Chapters 1–3 structure the only template?
10. **After deletion, should the repo keep its name** (`AI-Based-Investment-Analysis`) for the new from-scratch FYP build, or be renamed? The name fits the FYP; the contents will not.

---

*End of report. Understanding only — nothing deleted, nothing pushed, nothing modified in the old repo. Next step is Sohail's decision on the DROP list in §6, then deletion (only on his say-so), then the bootstrap + new FYP build into the emptied repo.*
