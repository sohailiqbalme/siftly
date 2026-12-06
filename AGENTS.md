# AGENTS.md

## What this is
Web-based and mobile, evidence-grounded investment analysis support for US-listed companies.
Educational only. No investment advice. University final year project (IIUI), F-23-020.
Pipeline is deterministic: data → validation → metrics → risk and peers → evidence.
The LLM only explains validated results. A claim verifier checks every statement before display.

## Hard rules (never break)
1. Every number shown to a user comes from deterministic code and has an Evidence record.
2. The LLM never extracts, calculates or invents numbers. It only explains validated results.
3. Every LLM statement passes the claim verifier. Unsupported claims are blocked.
4. No buy/sell/hold advice, no price prediction, no trading features, no personalised advice.
5. US market only for now. Other markets come later through a data adapter.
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

## Stack (exact versions)
| Layer | Tool | Version |
|---|---|---|
| Backend language | Python | 3.12.3 |
| Backend package manager | uv | 0.13.13 |
| Backend framework | FastAPI | 0.124.0 |
| Backend validation | Pydantic v2 / pydantic-settings | 2.12.5 / 2.12.0 |
| Backend migrations | Alembic | 1.18.0 |
| Backend lint/format | Ruff | 0.14.7 |
| Backend types | mypy (strict) | 1.19.0 |
| Backend tests | pytest (+ coverage) | 9.0.2 / 7.13.4 |
| Backend module checks | import-linter | 2.1 |
| Frontend language | TypeScript | 5.9.3 |
| Frontend build | Vite | 7.2.7 |
| Frontend UI | React | 19.2.1 |
| Frontend lint/format | ESLint / Prettier | 9.39.2 / 3.7.0 |
| Frontend tests | Vitest | 4.0.18 |
| Frontend i18n | react-i18next | 16.5.0 |
| Frontend API types | openapi-typescript | 7.10.1 |
| Mobile | React Native (proposed) | 0.83.0 |
| Database | PostgreSQL | 18 |
| Containers | Docker Compose | 2.x |
| Secret scan (pre-commit) | gitleaks | 8.30.0 |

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
(frontend/src/api/generated/). constitution.md. The SRS Word file in docs/source/.

## Known mistakes (add a line whenever an agent gets something wrong)
- (none yet)

## More detail
docs/02-architecture/architecture.md · docs/01-requirements/srs.md · docs/04-specs/ · specs/
