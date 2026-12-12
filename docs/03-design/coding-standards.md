---
id: DOC-CODING-STANDARDS
title: Coding Standards — Files, Folders and Names
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Coding Standards — Files, Folders and Names

## Purpose
This document is the detailed, system-only version of SRS section 3.11. The SRS states
the rules in short form; this document states the exact rules the code must follow.
If this document and the SRS disagree, the SRS wins — report the conflict, do not
silently edit either file.

## 1. One file, one function (single responsibility)
- A file does one thing: it fetches data, or calculates, or talks to the database, or
  shows a screen, or holds data shapes — never two of those in one file.
- A file that does two jobs is split into two files, each with one job.
- A function does one thing. A function that does two things is split.
- If a file cannot be given a clear name, its job is not clear yet. Make the job clear
  first, then name the file. Never hide an unclear job in a file called `utils.py`,
  `helpers.py`, `misc.py`, `common.py` or `other.py`. There are no `utils/` or `misc/`
  folders anywhere in the project.

## 2. One file, one function
- One file, one function: a file does exactly the one job its name says, nothing else.
- There is no limit on lines. A file is split only when it starts doing a second job,
  not when it reaches a number.
- A file doing two jobs is split into two files, each with one job. Splitting is not
  optional: a file doing five jobs is a defect, not a shortcut, however long or short
  it is.
- The same rule covers tests: one test file covers one source file; a test file that
  covers several source files is split the same way.

## 3. File header
- Every file starts with a short comment (1–3 lines) that says what the file does and
  which module it belongs to. Example: `# m3_analysis — return on equity: formula, inputs, worked example.`
- No file starts with code before its header comment.

## 4. Naming — Python (backend)
- Files and folders: `snake_case`, all lower case, words joined with `_`.
  Examples: `price_fetcher.py`, `return_on_equity.py`, `m3_analysis/`.
- Functions and variables: `snake_case`, and a function name starts with a verb.
  Examples: `calculate_roe()`, `fetch_filings()`, `company_name`.
- Classes: `PascalCase`. Examples: `Company`, `MetricResult`, `EvidenceRecord`.
- Constants: `UPPER_SNAKE_CASE`. Examples: `MAX_RETRIES`, `SESSION_START_HOUR_UTC`.
- Private names (used only inside one file): one leading underscore, for example
  `_clean_value()`.
- Names say what the thing does. `calculate_roe` is a good name; `calc`, `do_it`,
  `process_data`, `temp`, `data2` are not. No numbered names (`helper2.py`,
  `service_new.py`): a new version of a file replaces the old one, it does not sit
  beside it.

## 5. Naming — TypeScript (frontend and mobile)
- Component files: `PascalCase`, named after what the component shows.
  Examples: `PeerComparisonTable.tsx`, `EvidenceView.tsx`.
- Other files (hooks, helpers, services): `camelCase` or `kebab-case`, one style per
  folder, decided when the folder is created. Examples: `useCompanySearch.ts`,
  `formatCurrency.ts`.
- Components: `PascalCase`. Hooks start with `use` (`useCompanySearch`).
- No file called `utils.ts`, `helpers.ts` or `misc.ts`. A helper that cannot be named
  clearly belongs in the feature folder of the feature it serves, with a clear name.

## 6. Folder layout inside one backend module (vertical slice)
Every module folder follows the same vertical-slice layout, so any member can find anything:
```
backend/app/modules/m3_analysis/
  __init__.py        # only re-exports what api.py makes public
  api.py             # the public Python door ONLY: functions other modules may call
  router.py          # the FastAPI APIRouter (/api/v1/...) for this module
  schemas.py         # HTTP request and response Pydantic schemas for this module
  models.py          # SQLAlchemy ORM models (module-owned database tables)
  repository.py      # database reads and writes for this module only
  domain/            # pure deterministic logic: one file = one job/formula/rule
    return_on_equity.py
  adapters/          # external I/O adapters owned by this module (e.g. sec_edgar.py)
  README.md          # what this module does, in plain words
```
- `api.py` holds the public Python facade only. No database queries, no HTTP code.
- `domain/` holds pure deterministic logic, split one file per job/formula/rule (no monolithic `service.py`). It never talks to the database or HTTP directly.
- `repository.py` holds the database code. It never holds business logic.
- `router.py` holds the `/api/v1/` endpoints. Each endpoint is thin: it validates `schemas.py`, calls `api.py` / domain, and returns typed schemas.
- A module that does not need a file (for example, a module with no external adapters leaves `adapters/` empty or omitted) has no empty logic placeholders.
- New modules are copied from `backend/app/modules/_template/` and then populated as needed.

## 7. Folder layout — frontend, mobile, and shared packages
- Shared packages live in `packages/` (npm workspaces):
  - `packages/api-types/` — generated from `backend/openapi.json` via `make types` (never edit by hand)
  - `packages/i18n/` — single source of `en.json`, `ur.json`, and RTL helpers
  - `packages/shared/` (`@siftly/shared`) — platform-independent logic used by both web and mobile, one file one job grouped by feature (`api/` payload parsing and source status, `formatting/` date formatting, `i18n/` i18next initialisation); rendering and platform-only code stays in `frontend/` or `mobile/`
- Frontend (`frontend/src/`) and mobile (`mobile/src/`) share the same feature layout as screens grow:
```
frontend/src/
  features/
    search/            # one folder per screen or feature
      CompanySearch.tsx
      useCompanySearch.ts
      companySearch.test.tsx
    metrics/
    comparison/
    report/
    assistant/
  components/          # only components used by more than one feature
```
- The same layout applies to `mobile/src/`. Web and mobile share the same feature names and import `@siftly/i18n`, `@siftly/api-types`, and `@siftly/shared`.
- A component used by only one feature lives in that feature's folder, not in `components/`.

## 8. Tests mirror the source
- Every source file has a test file with the same name plus `.test` / `test_`:
  `domain/return_on_equity.py` → `test_return_on_equity.py` (backend), `PeerComparisonTable.tsx` →
  `PeerComparisonTable.test.tsx` (frontend).
- Test folders mirror the source folders: a test for `m3_analysis/domain/return_on_equity.py` lives
  in `backend/tests/unit/m3_analysis/test_return_on_equity.py`.
- Architecture invariants live in `backend/tests/architecture/` (`test_module_boundaries.py`,
  `test_api_contracts.py`, `test_registry_sync.py`, `test_ui_invariants.py`).
- A bug fix needs a new test that fails without the fix and passes with it.

## 9. What is checked, and when
- `make check` runs lint, format, types and tests. It must pass before any change is
  finished. A failing check is never skipped or weakened.
- `import-linter` checks the module direction (m1 → m2 → m3 → m4, m5 → m6 → m7 → m8,
  never backwards; M11 cross-cutting, never importing feature modules).
- `mypy` runs in strict mode on the backend; TypeScript runs in strict mode on the
  frontend and mobile.
- Ruff (backend) and ESLint + Prettier (frontend/mobile) enforce the naming and
  formatting rules above as far as a tool can. The one-function rule is checked by
  the reviewer, because no tool can judge it.

## 10. What the senior thesis said (and did not say)
- The senior CoWorkConnect thesis states no file, folder or naming rule. It only
  names its config files (vercel.json, wsgi.py, .python-version, requirements.txt)
  and its repo contents (README, API docs, setup, deployment, testing docs).
- The rules in this document are therefore the team's own practice, proposed by the
  team, to confirm with the supervisor. They are not presented as if the senior
  thesis used them.
