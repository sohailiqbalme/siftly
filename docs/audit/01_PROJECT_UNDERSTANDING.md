# 01 — Project Understanding

## Identity & Purpose
**Project:** AI-Based Investment Analysis and Decision Support System (AIDSS), IIUI BSCS Final Year Project F-23-020. Temporary product name: **Siftly**.  
**Mission:** Evidence-grounded fundamental investment research and educational decision support for students, non-expert investors, and researchers.

## Core Pipeline & Non-Negotiable Rules ([AGENTS.md](file:///Users/canopus/FYP/siftly/AGENTS.md))
`data (M1) → validation (M2) → metrics (M3) → risk (M4) & peers (M5) → evidence/reports (M6) → explanation/verification (M7) → assistant/voice (M8)`  
Cross-cutting auth/accounts: `M11`. Interfaces: `M9` (React web + React Native mobile). Evaluation: `M10`.

Hard boundaries enforced across the codebase:
- Every figure comes from deterministic code backed by an `Evidence` record; the LLM never computes or extracts numbers.
- Every LLM statement passes deterministic claim verification before display.
- Zero buy/sell/hold advice, price predictions, trading features, or personalized recommendations.
- Bilingual English + Urdu (RTL) with neutral financial icons only (no AI/robot/sparkle/magic-wand icons).
- Universal market-independent design via adapters & config (no Yahoo Finance; Tiingo backup-only; SEC EDGAR for filings, not prices).
- Thresholds, weights, and model names belong in `config/*.yaml`.
- Peer comparisons show median and range only (no ranking or "best company").

## Git State & Recent History
- **Branch:** `main` @ `e32e7b5` (ahead of `origin/main` `4a096db` by 2 cleanly rebased commits)
- **Unpushed local commits:**
  - `c6a1a03` — `feat: add query guard and enhance m7 explanation prompts and parsing` (rebased from `b71fe12`)
  - `e32e7b5` — `feat: add management script and update docker compose for postgres 18 and nginx unprivileged user` (rebased from `db9d17e`)
- **Latest `origin/main` commits:**
  - `4a096db` — `fix(search): render bilingual degraded-search notice web and mobile`
  - `0a84266` — `fix(sprint1): SOCKS test env, benchmark regeneration, manual review`
  - `b43f8cc` — `docs: record 10 critical issues fix`
  - `4139488` — `fix(price,risk,mobile): health state, threshold validation, Metro fix, Prettier`
  - `808884d` — `feat(auth,ops): API key endpoints, backup/restore, staging profile`
  - `ef18f1f` — `fix(assistant): line-item answers, false-premise correction, Urdu dates`
  - `e9d661e` — `fix(search,verifier): honest search degradation and period guard`
  - `858d6ff` — `docs: record black-and-white theme` (historical audit baseline)

## Previously Built Milestones
All Steps 1–12 plus frontend v3, v6, B&W theme, free-provider adapters, night-run T1–T10A, 10-critical-issues batch, and Sprint 1 stabilisation exist in code. Key unclosed items:
- Price provider remains `none` (`B2` / free-tier display terms unresolved).
- All 7 risk thresholds in `config/risk_rules.yaml` remain `null` (`D103`, awaiting supervisor).
- `OBS-001` filing-event observation awaits supervisor approval (`D102`).
- Native mobile projects (`android/`, `ios/`), voice recording on mobile, real SMTP sender, hosted staging/TLS, `D60` open-LLM benchmark, and `D61` user study remain absent/blocked.

## Explicit Scope Conflict Summary
The new approved master scope diverges from existing repository docs on:
1. **Pakistan (PSX) & US equal first-class markets** vs repo docs stating *"first version: US companies"* and *"no PSX pilot planned"* (`docs/README.md:37-38`, `ADR-0001`, `D82`).
2. **Full voice input & verified spoken output on both web and mobile** vs mobile lacking native recording/playback (`D55`, `D90`).
3. **Complete web/mobile parity** vs mobile keeping simplified auth/report/search/voice flows (`D56`, `D70`, `D90`).
4. **New requirements absent from repo:** `FR-25` (dated events), `FR-26` (Company Exposure Map), `FR-27` (what-if scenarios), `FR-28` (saved research/watchlists/notes/bookmarks/snapshot comparisons), `FR-29` (universal country/provider conformance), `FR-30` (complete local demo without mandatory paid services), and `RS-1` (separate research experiment) have **zero hits** in repo code or docs.
5. **Zero-budget vs display-licensed price data:** no free price provider permits public multi-user demo display of reverse-engineerable prices (`data-sources.md:40-66`).
