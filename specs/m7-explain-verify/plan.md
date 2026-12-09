# Plan: Explanation and verification layer
## Approach
Follow the Section 5 workflow in BOOTSTRAP.md: specify, plan, tasks,
implement one task at a time with tests, check (`make check`), update
docs, open a small pull request. Phases from the Step 9 prompt: Phase 1
spec/plan/tasks (this file set), Phase 2 verifier + fake adapter
skeleton, Phase 3 explanation + fallback + scope guard + notice, Phase 4
API + tests + docs + final verification. No push (local commits only,
one per task).

## Files and modules touched
- `specs/m7-explain-verify/spec.md`, `plan.md`, `tasks.md` (completed in place)
- `backend/app/contracts/assistant.py` — add `ExplanationStatement`,
  `LlmCallRecord`; add `notice_key` to `VerifiedExplanation`
  (default `"app.educationalNotice"`)
- `backend/app/modules/m7_explain_verify/` — the build:
  - `domain/errors.py` — `ExplainDomainError` (FR-24.1 style)
  - `domain/number_match.py` — Decimal match at NUMERIC(20,6) (D29 rule)
  - `domain/verifier.py` — `verify_statements` (M7-02)
  - `domain/fallback.py` — deterministic template answers (M7-03)
  - `domain/scope_guard.py` — out-of-scope classification + decline text (M7-04)
  - `domain/notice.py` — `NOTICE_I18N_KEY` constant (M7-05)
  - `domain/explanation.py` — assemble a `VerifiedExplanation` from a
    verified draft (join supported statements, hypothesis prefix,
    fallback when any claim is blocked)
  - `domain/call_log.py` — structured NFR-9 log line per LLM call (M7-07)
  - `adapters/llm_adapter.py` — `LlmAdapter` protocol, `LlmPrompt`,
    `LlmDraft`
  - `adapters/fake_llm_adapter.py` — `FakeLlmAdapter` (deterministic,
    evidence-faithful, optional draft override for tamper tests)
  - `api.py` — `explain_finding`, `explain_report`,
    `verify_statements` (public facade only)
  - `router.py` — three endpoints under `/api/v1/explain`
  - `schemas.py` — `ExplainRequest`, `VerifyRequest`
  - `models.py`, `repository.py` — stay empty: no persistence in this
    step (M7-03, D32)
  - `README.md` — module summary
- `backend/app/main.py` — mount the explain router, register
  `ExplainDomainError` in the domain-error handler
- `backend/tests/unit/m7_explain_verify/` — unit tests per domain file
  (verifier, number match, fallback, scope guard, notice, fake adapter,
  call log, explanation assembly, api errors)
- `backend/tests/integration/test_m7_explain_verify_flow.py` — end-to-end
  from seeded TEST data through the fake adapter (explain a real report,
  explain a finding, tampered-explanation fallback, scope decline,
  fail-closed cases)
- `backend/tests/invariants/test_invariants.py` — UN-SKIP and rewrite
  `test_llm_number_without_evidence_is_blocked` as a real test (M7-10)
- `backend/openapi.json`, `packages/api-types/src/generated.ts` —
  regenerated via `make openapi types`
- Docs: `docs/04-specs/explanation.md` (new), `docs/04-specs/llm-verification.md`
  (companion update), `docs/03-design/api.md`, `docs/01-requirements/rtm.md`,
  `docs/06-management/pending-decisions.md` (§10, D30–D36), STATUS.md,
  CHANGELOG.md; handover decisions list
  (`~/workspace/your_files/fyp-handover/DECISIONS-FOR-END-OF-PROJECT.md`,
  section D, D30–D36)

## Data and contracts
Contracts in `backend/app/contracts/` (assistant.py, extended, no new
contract file — spec M7-01, D30). Module imports only through `api.py`:
M7 reads M6 (`build_report`), M4 (`list_latest_findings`), M2
(`get_company`, `list_valid_statements`) through their public APIs only;
import direction m7 → m6/m4/m5/m3/m2, never backwards. No new migration,
no new table. Evidence is the only source of numbers.

## Errors and edge cases
- Unknown company → 404 `not_found`; company with no validated
  statements → 422 `insufficient_data`; unknown rule id → 404 (checked
  before inputs are loaded); finding with no persisted run → 404.
- Number statement with out-of-range evidence index, non-decimal
  evidence result, or mismatched value → blocked, fallback answer.
- Evaluative statement naming an unknown finding or a wrong label →
  blocked, fallback answer.
- Causal statement without the hypothesis flag → blocked, fallback
  answer; flagged → shown with "Hypothesis: " prefix.
- Out-of-scope question → `scope_declined` before any LLM call, no
  adapter invoked, no evidence loaded beyond the company check.
- Empty draft (no statements) → deterministic fallback (nothing verified
  to show).
- Report with no computed metric and no finding → fallback text states
  there is nothing to explain (still from the evidence, never invented).

## Test strategy (unit, golden, invariant)
Unit tests for every domain file (verifier kinds, number-match precision
cases including "0.12" vs "0.120000" and a real mismatch, fallback
content, scope-guard decline + in-scope pass, notice key in both
locales, fake adapter determinism + tamper override, call-log fields).
Integration tests from seeded TEST data through the HTTP endpoints
(explain report end-to-end, explain finding, tampered draft → fallback,
scope decline, 404/422 cases). Invariant test un-skipped and real.
No golden tests (M7 calculates no metric). No test calls a real LLM or
the internet.

## Risks
- The fake adapter could hide a real-adapter mismatch: the interface is
  kept narrow (prompt in, draft out, declared call record) so a real
  adapter plugs in without touching the verifier.
- Keyword scope guard is narrow by design: it declines only the
  out-of-scope classes FR-13 names; anything else passes to explanation
  (fail-closed only for advice/prediction, not for ordinary questions).
- English-only template/decline text: Urdu wording is a supervisor
  decision (D36); the texts are fixed strings in the domain layer, not
  scattered, so translation is one change per text.
