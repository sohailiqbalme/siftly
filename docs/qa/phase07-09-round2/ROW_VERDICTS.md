# Phase 07-09 round-2 row verdicts (2027-01-01, branch cont-g, local only)

Ledger (`docs/master-implementation-ledger.md`) was not edited, per
instruction. These verdicts record what round-2 live wiring changed.
PASS means wired into the live path and covered by a focused test;
PARTIAL and BLOCKED are stated plainly and never rounded up.
PSX/news/macro/book/native remain blocked; no advice, demo data or
personal data goes to any model.

## What was wired

- Planner + allowlisted tools execute on every live ask
  (`_resolve_turn`/`_run_plan_tools` in M8 `api.py`); the returned
  conversation context names the plan intent and tools used, and
  education/product-help tool hits answer definition/unmatched
  questions with licence-labelled evidence.
- Sentence-evidence pipeline gates the live LLM draft path in M7
  `_generate_explanation`: number statements bind to evidence facts
  (entity via alias config, period, sign, unit/currency/magnitude,
  denominator from formula, attribution, invented links); a blocked
  draft regenerates boundedly with failure reasons, then falls back.
- Profit reconciliation live caller: profit-change questions read the
  two latest validated annual statements and state arithmetic
  contributions plus the unexplained residual. The canonical model
  carries no `operating_expenses` line, so that contribution stays
  missing and lands in the residual — never derived.
- Conversation persistence: migration `0017_assistant_conversations`
  (owner-scoped context row + `assistant_history.conversation_id`).
  Switch/clear/compare/follow-up date/correction/topic act on the
  persisted thread in API, web and mobile (context bar, server
  follow-ups, correction hint, new-conversation reset). Another
  user's conversation id is 404; no claim text is carried.
- History retention/deletion/export endpoints, owner-only:
  `DELETE /history/{id}`, `POST /history/delete`,
  `POST /history/retention/run`, `GET /history/export`. Retention
  length remains provisional and labelled as such.
- Retrieval licence labelling: repo-authored collections are
  internal-use only (project licence not chosen) in tool results,
  standalone evidence and knowledge answers; blocked collections say
  no licensed source. Ranking is lexical + local TF-IDF, named
  honestly (`tfidf_local`, "not semantic embeddings").

## Row verdicts

### Phase 07 retrieval + tools

| Rows | Verdict | Note |
| --- | --- | --- |
| P07-001..004, 008, 009 | PASS | Repo-owned versioned collections, internal-use labelled, live in ask path |
| P07-005 | BLOCKED | Company disclosures beyond filing pipeline / PSX: no licence |
| P07-006 | PARTIAL | Mechanism explanation only; indicator values blocked (no licensed source) |
| P07-007 | BLOCKED | Published events/news: no licensed source |
| P07-010 | PASS | Only approved repo guidance indexed; private/secret/dev text rejected at load |
| P07-011 | PASS | Permission-filtered lexical retrieval, live |
| P07-012 | PARTIAL | Local TF-IDF honestly labelled; not semantic embeddings |
| P07-013 | PASS | Entity aliases + ambiguity clarification, named company wins live |
| P07-014..016 | PASS | Temporal filters, relevance floor, deduplication |
| P07-017 | PARTIAL | Labelled evaluation harness exists; no ≥95% relevance gate measured |
| P07-018, 019 | PASS | Untrusted text bounded/stripped; no raw/personal data to a model |
| P07-020 | BLOCKED | NewsPulse not integrated (no licensed news) |
| P07-021..030 | PASS | Typed allowlisted read-only tools, per-call permissions, executed live |
| P07-031, 032 | BLOCKED | News/macro tools return not-available (no licensed source) |
| P07-033 | PARTIAL | Personal research tool is owner-only history ids, not full research search |

### Phase 08 explanations

| Rows | Verdict | Note |
| --- | --- | --- |
| P08-001 | PASS | Understanding/retrieval/computation/composition/verification separated live |
| P08-002 | PARTIAL | Issue+period specific live; expertise wording via pipeline/planner, limited in live templates |
| P08-003, 004, 006, 007 | PASS | Revenue/costs/financing/tax contributions, live caller |
| P08-005 | PARTIAL | Operating expenses not in canonical model; missing, in residual |
| P08-008 | PASS | Arithmetic vs management vs association vs unsupported causality labelled |
| P08-009 | PARTIAL | False-premise correction live; uncertainty stated, not exhaustive |
| P08-010..017 | PASS | Sentence-evidence binding live in LLM draft path (entity judged when issuer known) |
| P08-018 | PASS | Bounded regeneration, then verified fallback; nothing streams unchecked |
| P08-019 | PASS | Deterministic fallback only on genuine failure; frequency/reasons counted |

### Phase 09 assistant

| Rows | Verdict | Note |
| --- | --- | --- |
| P09-001..009 | PASS | No-company gating removed; auth respected; named-before-selected |
| P09-010 | PASS | Name resolution before selected context; material ambiguity clarifies |
| P09-011..017 | PASS | Switch/clear/compare/follow-up/correction/topic persisted, owner-isolated |
| P09-018 | PASS | Query planner + verified tools in live path (deterministic classifier inside planner) |
| P09-019 | PASS | Inline clickable evidence, source panels, server follow-ups web+mobile |
| P09-020..023 | PASS | English/Urdu RTL/Roman Urdu/mixed detected; answer language en/ur |
| P09-024..026 | PARTIAL | Voice/transcript/read-aloud on web; native device evidence blocked |
| P09-027 | PASS | Retention/deletion/export endpoints owner-only; period provisional |
| P09-028 | PASS | Neutral branding, no AI icon |
| P09-029..044 | PARTIAL | J1-J8 strengthened on web+mobile with synthetic fixtures; book+page, PSX and native legs blocked |

## Evidence

- Backend: `tests/integration/test_m8_round2_live_wiring.py` (switch/
  follow-up/correction/topic/clear, compare + cross-user isolation,
  profit reconciliation, history delete/export/retention owner-only,
  ambiguity + advice decline), M7 live sentence-evidence/regeneration
  unit test, retrieval licence/TF-IDF unit test, existing M7/M8 suites.
- Web/mobile: `AssistantJourneys.test.tsx` J1-J8 legs with
  conversation-id assertions.
- Gates: see the task report for exact gate results on this tree.
