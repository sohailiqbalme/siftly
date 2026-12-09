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
17. Development method (SRS 3.11.1, proposed, to confirm with supervisor): iterative and incremental. Build in small rounds, test each round, check it at a gate, then start the next round. No Waterfall.
18. Architecture (SRS 3.11.2, proposed, to confirm with supervisor): modular monolith. One backend, one database, strict modules M1–M11, each with its own public API. No microservices.
19. Folder structure (SRS 3.11.3, proposed, to confirm with supervisor): folders by feature, by module. Top level by platform (backend, frontend, mobile, docs, specs, infra). Backend by module, one folder per module. Shared things only in core/ and contracts/. Frontend and mobile organise by feature when screens grow.
20. File rules (SRS 3.11.4, proposed, to confirm with supervisor): one file, one function — a file does exactly the one job its name says, nothing else. There is no limit on lines: a file is split only when it starts doing a second job, not when it reaches a number. No utils/ or misc/ folders or files. Full detail in docs/03-design/coding-standards.md.

## Stack (exact versions, resolved 2026-12-06 — see uv.lock / package-lock.json)
| Layer | Tool | Version |
|---|---|---|
| Backend language | Python | 3.12.3 |
| Backend package manager / YAML | uv / PyYAML | 0.13.13 / 6.0.4 |
| Backend framework | FastAPI | 0.165.2 |
| Backend validation | Pydantic v2 / pydantic-settings | 2.14.4 / 2.16.4 |
| Backend DB | SQLAlchemy / psycopg / Alembic | 2.1.10 / 3.3.9 / 1.20.1 |
| Backend server / HTTP | uvicorn / httpx | 0.55.0 / 0.29.0 |
| Backend lint/format | Ruff | 0.17.6 |
| Backend types | mypy (strict) | 2.4.1 |
| Backend tests | pytest / pytest-cov / pytest-asyncio / httpx2 | 9.2.0 / 7.1.0 / 1.5.0 / 2.18.0 |
| Backend module checks | import-linter | 2.17 |
| Frontend language | TypeScript | 5.9.3 |
| Frontend build / UI | Vite / React | 7.3.8 / 19.3.1 |
| Frontend lint/format | ESLint / Prettier | 10.16.0 / 3.10.2 |
| Frontend tests | Vitest / jsdom / Testing Library | 4.1.12 / 27.4.0 / 16.3.3 |
| Frontend i18n | react-i18next / i18next | 16.6.6 / 25.10.10 |
| Frontend API types | openapi-typescript | 7.13.0 |
| Mobile | React Native (proposed) | 0.88.1 |
| Database | PostgreSQL | 18 |
| Containers | Docker Compose | 2.x (verify on a machine with Docker) |
| Secret scan (pre-commit) | gitleaks | 8.30.1 |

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
- Modules live in backend/app/modules/<name>/ (vertical slice: `__init__.py`, `api.py`, `router.py`, `schemas.py`, `models.py`, `repository.py`, `domain/`, `adapters/`). Other modules import only `<name>/api.py` (AST + import-linter enforced).
- Shared data shapes live in backend/app/contracts/; domain configs live in `config/*.yaml`.
- Direction: m1 → m2 → m3 → m4, m5 → m6 → m7 → m8. Never backwards (import-linter checks this).
- M11 (accounts) is cross-cutting: M8, M9, and mobile may use M11. M11 never imports feature modules.
- Copy modules/_template/ for a new module.
- Fault isolation: if one module is empty, broken or missing, the rest of the system must still work and still produce results. A module fails on its own part only, never for the whole system.

## If you change X, also update Y
| Change | Also update |
|---|---|
| Formula | docs/04-specs/formulas.md, golden tests, RTM |
| Risk rule | docs/04-specs/risk-rules.md, rule tests |
| API endpoint | run `make openapi types`, API tests, docs/03-design/api.md |
| Database table | migration, docs/03-design/database.md, Pydantic model |
| Auth or login | docs/04-specs/auth.md, auth tests, RTM (FR-19) |
| Big decision | new ADR in docs/02-architecture/decisions/ |
| Any task | STATUS.md, CHANGELOG.md |

## Do not touch without asking
Applied migrations. Expected files in backend/tests/golden/. Generated files
(packages/api-types/src/generated.ts). constitution.md. The SRS Word file (Google Drive folder "BSCS FYP DOC" and ~/workspace/your_files/fyp-srs-ai-investment-analysis/ — the repo keeps only the living copy docs/01-requirements/srs.md).

## Known mistakes (add a line whenever an agent gets something wrong)
- Never pipe pytest through `grep | tail` in a commit chain: the pipeline's exit code is
  tail's (0), so failures are hidden and a bad commit can be made. Run pytest without a
  pipe before committing, or check `${PIPESTATUS[0]}`. (Step 12, T013.)

## More detail
docs/02-architecture/architecture.md · docs/01-requirements/srs.md · docs/04-specs/ · specs/ · docs/03-design/coding-standards.md (file, folder and naming rules)
