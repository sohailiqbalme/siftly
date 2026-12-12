# Plan

Coordinator pre-work (shared files, one commit): spec/plan/tasks,
config/providers.yaml, Settings env fields, .env.example entries,
production-validator change (LLM key no longer required — free
fallback is honest), test_config update.

Parallel workers, disjoint ownership, no commits by workers:
- A prices+macro backend: m1 adapters/domain/router/schemas,
  contracts/macro.py, backend tests for m1, adapters README.
- B LLM backend: m7 adapters/api/domain call-log, backend tests m7.
- C voice: m8 adapters/api, frontend assistant TTS detection,
  tests m8 + assistant frontend, i18n additions (append-only keys).
- D UI wiring (after A contract): frontend market/company/sources,
  api client, i18n additions (append-only), frontend tests.
  D starts once A's endpoint shape is fixed by spec (it is, above);
  integration fixes by coordinator.

Coordinator integration: make openapi types if endpoints changed,
docs (api.md, STATUS, CHANGELOG, decisions D93+ in repo +
handover + easy-wording), full make check, prod build, Playwright,
grep proofs, commits per area. No push.
