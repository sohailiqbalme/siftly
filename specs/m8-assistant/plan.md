# Plan: Fundamental Analyst Assistant
## Approach
Follow the Section 5 workflow in BOOTSTRAP.md: specify, plan, tasks,
implement one task at a time with tests, check (`make check`), update
docs, open a small pull request. Phases from the Step 10 prompt:
Phase 1 spec/plan/tasks (this file); Phase 2 classification + cited
answers; Phase 3 history + voice + languages; Phase 4 API + tests +
docs. One commit per task (`feat(m8): …` / `fix(m8): …`), local only,
never pushed. Gates waiting for Sohail's approval do not stop the build
(his 2026-12-09 instruction); decisions stay as `TODO(supervisor)` for
the end of the project.
## Files and modules touched
- `specs/m8-assistant/` — spec.md, plan.md, tasks.md (completed in place).
- `backend/app/contracts/assistant.py` — add `AssistantAnswer` and
  `AssistantHistoryEntry` (no new contract file).
- `backend/app/modules/m8_assistant/` — the vertical slice, built inside
  the bootstrap skeleton:
  - `domain/classifier.py` — deterministic intent classification (M8-01).
  - `domain/templates.py` — en + ur answer templates (M8-06).
  - `domain/draft_builder.py` — deterministic cited-answer drafts (M8-02).
  - `domain/errors.py` — `AssistantDomainError` (M8-07, M8-08).
  - `domain/history.py` — history entry assembly (M8-04).
  - `adapters/speech_adapter.py` — `SpeechAdapter` protocol + `SpeechOutput`.
  - `adapters/fake_speech_adapter.py` — deterministic fake (M8-05).
  - `models.py` — `AssistantHistoryRow` + immutability guard (M8-04).
  - `repository.py` — history persistence, ORM, owner-scoped reads (M8-04).
  - `api.py` — `ask_question`, `ask_question_by_voice`, `list_history`,
    `get_history_entry` (M8-07). Reads figures only through M7/M6/M5/M4/
    M3/M2 `api.py` (never another module's tables or domain).
  - `schemas.py` — `AskRequest`, `VoiceAskRequest` (M8-07).
  - `router.py` — four endpoints under `/api/v1/assistant` (M8-07).
  - `README.md` — updated to describe the built module.
- `backend/alembic/versions/0005_m8_assistant_history.py` — new table
  (M8-04). Applied migrations 0001–0004 are never edited.
- `backend/app/main.py` — mount the assistant router; register the
  `AssistantDomainError` handler.
- `backend/openapi.json`, `packages/api-types/src/generated.ts` —
  regenerated via `make openapi types` (endpoints changed).
- Tests: `backend/tests/unit/m8_assistant/` (classifier, templates,
  draft builder, voice adapters, api, history repository),
  `backend/tests/integration/test_m8_assistant_flow.py` (end-to-end ask,
  voice, history round-trip, login gate),
  `backend/tests/integration/test_m2_schema_and_migrations.py` (0005
  upgrade/downgrade cycle), `backend/tests/invariants/test_invariants.py`
  (M8 invariant: no number without metric, period, formula, source).
- Docs: `docs/04-specs/assistant.md` (new companion),
  `docs/03-design/api.md`, `docs/03-design/database.md`,
  `docs/01-requirements/rtm.md`, `docs/06-management/pending-decisions.md`
  (new §11), `docs/05-quality/test-plan.md` (M8 invariant),
  `STATUS.md`, `CHANGELOG.md`; handover decisions list section D
  (D37–D44).
## Data and contracts
Contracts in `backend/app/contracts/assistant.py` (`VerifiedExplanation`
reused; `AssistantAnswer`, `AssistantHistoryEntry` added). Module
imports only through `api.py`. Import direction m8 → m7, m6, m5, m4, m3,
m2, m1; M8 may use M11 `require_current_user`. History table
`assistant_history` (id, user_id FK `users.id` cascade, company_id FK
`companies.id` cascade, question, input_method, language, answer_json,
created_at; immutable, append-only). No analysis snapshot is written by
M8, so the snapshot EXISTS read-back pattern does not apply to history
(keyed by user, not by snapshot); an interleave regression test proves
history listing is unaffected by other modules' snapshot writes.
## Errors and edge cases
- Unknown company 404; no validated statements 422 `insufficient_data`;
  unknown peer 404; history entry missing or another user's 404;
  anonymous caller 401 (login gate); invalid language 422.
- Out-of-scope question → `scope_declined` answer, saved to history.
- Unmatched question, metric not computed, fewer than 3 peers, no
  comparison available → "not available" with a reason, mode
  `deterministic_fallback`, never a guessed number.
- A question naming a year with no result for that period → not
  available with a reason (latest period is used only when no year is
  named).
- History save failure → the ask fails with the standard error; an
  answer is never returned without its saved record.
- The scope guard runs before any load for out-of-scope questions
  (inside M7 `explain_*`); the request is otherwise validated before
  inputs are loaded, so a load failure is never misreported as 404.
- Voice: the fake adapter ignores audio bytes; a real provider is a
  later adapter, never a change to the ask flow.
## Test strategy (unit, golden, invariant)
Unit tests for the classifier (each intent + unmatched + Urdu intent
words + period year + aliases), templates (Urdu text carries unchanged
numbers/tickers/formulas/sources), draft builder (every number cited;
missing evidence → not available), voice adapters (spoken question
follows the typed path; spoken answer equals the verified text),
history repository (per-user isolation, login gate, immutability,
interleave), api (404/422/401 paths, scope decline, summary/finding
reuse of M7). Integration tests: ask a real question end to end from
seeded TEST data through M7 verification; history round-trip; spoken
question end to end; Urdu answer end to end. Invariant test: an
assistant answer never shows a number without its metric, period,
formula and source. No golden tests — M8 calculates nothing. Migration
test: 0005 upgrade/downgrade/re-upgrade cycle.
## Risks
- The scope guard is reachable only through M7 `explain_*`, so each
  targeted question pays for one discarded generation (fake adapter:
  free, deterministic, logged). Accepted trade-off, recorded in D40.
- Urdu template wording is drafted by the build, not confirmed by the
  supervisor (D43) — it must be confirmed at the end of the project,
  and the dynamic reason text stays English inside Urdu sentences.
- The fake speech adapter's canned transcript fixes the spoken test
  question; a real provider is a later adapter swap, not a flow change.
- `docker compose up` still needs the Mac (no Docker on this VM) —
  record in STATUS.md, do not claim it passed.
