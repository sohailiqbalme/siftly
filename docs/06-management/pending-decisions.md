---
id: DOC-PENDING-DECISIONS
title: Pending Decisions
version: 0.2
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-12
---

# Pending Decisions

The shared repo copy of the decisions that are still open. Nothing here blocks the
build: each item has a fallback the build uses meanwhile, and the item is decided at
the end of the project (see `DECISIONS-FOR-END-OF-PROJECT.md` in the handover folder,
which is the fuller record — the two copies are reconciled after each push).

## 1. Step 1 review items (A1–A3)

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| A1 | 11-table model vs SRS diagrams (markets / exchanges / instruments are in FR-3's text, not in Fig 3.6/3.7). Confirm the 11-table model as built, or update the diagrams. | Built as the 11-table model; diagrams unchanged. | Open |
| A2 | Table names — ERD says `statements` / `peer_comparison_results`; build uses `financial_statements` / `peer_comparisons`. | Built names kept. | Open |
| A3 | PriceBar OHLCV fields — diagram shows only date / close / currency. Confirm open / high / low / volume belong. | OHLCV built in. | Open |

## 2. Step 4 open TODOs (status after Step 5 Phase 0, G1–G2)

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| VAL-015 floor | Confirm the provisional `Decimal("1000")` baseline floor for the pair branch of `rule_val_015_detect_mis_scaling`, or set a different number. | Provisional `Decimal("1000")` floor in `backend/app/modules/m2_validation/domain/rules_consistency.py`, marked `TODO(supervisor)`; unit test `test_val_015_pair_branch_baseline_floor` proves a $1 → $5,000 pair does not flag while a $2,000 → $2,000,000 pair still flags. | Open — provisional value in code |
| VAL-012 tolerance | Confirm the provisional `Decimal("1")` USD rounding tolerance for `gross_profit == revenue - cost_of_goods_sold`, or set a different number. | Provisional `Decimal("1")` tolerance in the same file, marked `TODO(supervisor)`; unit test `test_val_012_one_dollar_rounding_tolerance` proves a $1 difference passes and a $2 difference flags. | Open — provisional value in code |
| VAL-009 staleness | Confirm the 400-day staleness warning (`VAL-009`). | Kept as a warning (non-blocking). | Open |
| VAL-011 fiscal year | Confirm 52/53-week fiscal year-end handling (`VAL-011`). | Kept as a warning (non-blocking). | Open |
| Step 1 decisions C1–C3 | Confirm all 6 contracts finalised; Decimal precision (money NUMERIC(20,4), ratios NUMERIC(20,6)); MarketDataSource interface shape. | As built. | Open |

## 3. Supervisor decisions (roadmap §5 order)

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| B1 | FR-19 wording + open numbers (M11 as built: Argon2id pinned; 12 endpoint paths; first Admin by operator CLI, no auto seed; `is_active` field; email verification OFF by default; delete removes the user row; provisional numbers — session 60 min, reset link 30 min, verification link 30 min, lockout 5 fails → 15 min, rate limits login 10/15 min per IP+email, reset 5/60 min per email, password min 8 chars). | Built exactly as listed; every number marked provisional / `TODO(supervisor)`. | Open |
| B2 | Primary licensed price provider + Tiingo-backup / free-tier licence point. Yahoo is rejected; Tiingo is backup only. | Free-provider adapters built and key-blocked (D93–D95, D98): Twelve Data + Massive free EOD behind `MarketDataSource`, config-selected, fail-closed without a key; the fake source is tests-only. A licensed/paid primary is still TBD for any public/commercial deployment. | Open — free fallback built (D93–D98) |
| B3 | LLM provider, model, cost budget (NFR-9). | Free-provider adapters built and key-blocked (D93, D96): Gemini free primary + Groq free backup behind the `LlmAdapter` port, verifier unchanged, deterministic fallback without keys; the fake adapter is tests-only. Paid provider/model/budget still TBD. | Open — free fallback built (D93, D96) |
| B4 | NFR-1–NFR-10 targets (all provisional). | Built to the provisional numbers; marked `TODO(supervisor)`. | Open |
| B5 | 30-company / 5-sector candidate list (proposed set in `config/companies.yaml`, unapproved). | Prototype set used for golden tests (≥10 companies); full list stays `TODO(supervisor)`. | Open |
| B6 | FR-20 public cover page approval + build order. | Not built until Step 11. | Open |
| B7 | React Native confirmation (mobile platform, proposed). | Mobile built on React Native as proposed; confirm or swap. | Open |
| B8 | Charting library + TypeScript / E2E test tools. | No charting library picked; no E2E tool picked — both `TODO(supervisor)`. | Open |
| B9 | SRS template confirmation (senior thesis style). | SRS follows the senior thesis style as built. | Open |
| B10 | Workload split + M11 owner (4 members, equal split, no names yet; M11 owner open). | No member names in code or docs until the team confirms. | Open |
| B11 | Proposal §5.3 optional scope in or out. | Optional scope not built. | Open |
| B12 | FR-21–FR-24 wording confirmation. | Built as worded in the SRS. | Open |
| B13 | Rate-limit / lockout numbers (FR-23.7) and backup schedule (FR-24.4). | Provisional numbers from B1 used; backup schedule `TODO(supervisor)`. | Open |
| B14 | Exact API endpoint paths (proposed in each step's spec). | Built as proposed per step; confirm at the end. | Open |
| B15 | Thesis structure: official 6-chapter template vs provisional 8-chapter outline. | Decided by Sohail 2026-12-12: 8-chapter form; Drive 8-chapter thesis is the rewrite base. | Open — supervisor confirmation still to be sought |

## 4. Step 5 decisions (D0–D5) — settled in the build, open for confirmation

Recorded in `specs/m3-analysis/spec.md` and in section D of the handover decisions
list. What Step 5 settled: formula set is the 26-formula catalogue (D0); golden-test
companies are 10 named companies from the proposed 30-candidate list — AAPL, MSFT,
NVDA, GOOGL, JNJ, JPM, BAC, AMZN, CAT, GE (D1); trend shape is `previous_value` /
`change` / `direction` carried as optional fields on the `MetricResult` contract,
with a validator (D2); "not applicable" rules are listed per formula in the spec
(D3); golden tolerances are written in each golden test — ratios/multiples ±0.001,
money ±0.01, Z-Score ±0.01, F-Score exact (D4); metric persistence is a new
`MetricResult` row per run under a new snapshot id, never an edit in place (D5).
All 10 golden fixtures are built and their tests pass (11 golden tests, including
the per-formula coverage test).

What Step 5 opened (section D of the handover decisions list, D9–D12):

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| D9 | Golden-fixture mapping rules (a)–(aa): per-company choices for turning filing lines into fixture items — store as reported, disclose, never derive or guess. Includes: short-term debt = commercial paper / short-term debt + current portion of term debt (a); gross profit stored only when the filing reports it (b) — **decider changed 2026-12-11 (Sohail): rule (b) only is decided by the TEAM, supervisor only for critical and important decisions; the rest of D9 is unchanged**; AAPL MET-013 insufficient_data (c); MSFT MET-022 insufficient_data (d); bank mapping rules (e); NVDA split-adjusted prices ×10 (f); GOOGL short-term debt / D&A / long-term debt presentation (g–i); JNJ operating income / retained earnings / shares / net income (j–l); JPM cash / capex / short-term debt (m–o); AMZN dividends / trade receivables / D&A (p–r); CAT interest / capex / trade receivables (s–u); GE COGS sum / interest not stored / net income / continuing OCF / D&A sum (v–z); GE 2022 balance sheet on the original FY2023 10-K basis vs 2023/2024 restated for the Vernova spin-off (aa). | Each fixture's `notes` record the rule and the values used; the engine fails closed where an input is absent. | Open |
| D10 | Apple interest expense: no interest expense is reported in Apple's 10-K, so MET-013 is `insufficient_data` for AAPL. "Cash paid for interest" is a cash figure, not interest expense, and is not used. | MET-013 `insufficient_data` for AAPL. | Open |
| D11 | Item-key vocabulary gap: M1's XBRL map uses `capex` and `depreciation_amortization`; M3 reads `capital_expenditure` and `depreciation_and_amortisation`. Which vocabulary wins, or a mapping layer? | Fixtures feed M3 directly with M3 keys; M1↔M3 wiring is not built yet. | Open |
| D12 | Shares outstanding (M3-08): period-end count as reported on the filing cover page (as built) vs weighted-average shares. | Period-end count used for EPS, BVPS, EV and DPS. | Open |

The full 30-company list stays `TODO(supervisor)` (B5).

## 5. Step 6 decisions (D0–D5) — settled in the build, open for confirmation

Recorded in `specs/m4-risk/spec.md` and in section D of the handover decisions
list (D13–D14). What Step 6 settled: the rule set is the 8-rule catalogue
(D0); a null threshold returns a neutral observation stating the threshold is
not set, with no risk judgement on that leg, while the two threshold-free
legs (RULE-002 negative net income, RULE-004 negative free cash flow) are
still judged (D1 + refinement); rule inputs are M3 `MetricResult`s for
RULE-001–RULE-005, validated statement items (M3-side keys) for
RULE-006/RULE-007, and the FR-3 validation result for RULE-008 (D2); labels
are `risk_finding` for a fired rule and `neutral_observation` otherwise
(D3); persistence is a new `RiskFinding` row per run under a new snapshot
id, never an edit (D4); the API is `evaluate_rules` / `evaluate_rule` /
`evaluate_and_persist_rules` / `list_latest_findings` plus three
`/api/v1/risk` endpoints (D5). No new migration was needed (Step 1
`risk_findings` table). All thresholds stay null in
`config/risk_rules.yaml` (`TODO(supervisor)`).

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| D13 | Null-threshold refinement (Step 6, D1): RULE-002 net-income-negative and RULE-004 FCF-negative legs are still judged when the threshold is null; every threshold-dependent leg returns "threshold not set" with no judgement. | Built as proposed in the Step 6 spec; threshold-free legs fire. | Open |
| D14 | Period matching (Step 6): M4 matches metric results to statements by `period_end` (same matching M3 read-back uses); annual and quarterly filings sharing one period-end date are not distinguished. | Annual 10-K data used; no such collision in the test data. | Open |
| D21 | Gap handling (Step 6 verification): RULE-005 consecutive falls and the RULE-006/007 prior-period comparison use the previous *available* computed value / validated statement — a missing or non-computed middle period does not break the run. | Built as previous-available; no adjacency check. Confirm whether a gap must break the run. | Open |

## 6. Decisions for Sohail alone

Where the finished build lives; old repo deletion (only on his say-so); project name
(deferred); BYOK (deferred, not built); each push needs his explicit yes; D1
vertical-slice adoption confirmation. See section A of the handover decisions list.

## 7. Agent Review Team 2026-12-09 — open decision items (review findings)

The review (verdict "Ready with caveats", 0 BLOCKERs, 0 fixable MAJORs remaining)
left these items as decisions for the end of the project — recorded here as TODOs,
with no API-surface change now. Full detail is in the handover triage note
(`REVIEW-2026-12-09-TRIAGE.md`, "Developer findings" + "Deferred M3") and in
section D of the handover decisions list.

Numbering note: these review items were first recorded as D9–D20 in the handover
list, but those numbers already mean Step 5/6 items in §4–§5 above. They are
renumbered here (and in the handover list) to **R01–R12** so no ID collides;
each row is keyed by its R-number, with the review finding ID in brackets.

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| R01 [M4] | Public API auth model: ingest / search / `POST /validation/all` endpoints are unauthenticated. Ingest is now per-IP rate limited; auth itself is still undecided (see D100). | Unauthenticated as built; ingest rate-limit-only for now (D100). **Decider changed 2026-12-11 (Sohail): the TEAM decides this — the supervisor helps only with critical and important decisions.** | Open — team |
| R02 [M5] | Delete-account password re-auth: deleting your own account needs no password check; adding the field changes the delete request contract. | As built (no re-auth). Decide whether to require the password. | Open |
| R03 [M6] | Production / HTTPS profile: `auth_cookie_secure` defaults False; nothing enforces HTTPS in production. | Default False; docs note added. Decide the production profile. | Open |
| R04 [M20] | `POST /validation/all` unbounded batch: no cap or pagination on the synchronous batch endpoint. | As built. Decide a cap or pagination. | Open |
| R05 [M3] | Register leaks email existence: register still returns 409 `email_exists`. | Rate limit added; the 409 stays. Decide the response. | Open |
| R06 [P8/P19] | Pagination: `list_users` and the statements endpoint have no pagination. | As built. Decide the page size and shape. | Open |
| R07 [A11] | Rate limiter is per-process: needs a shared store before multi-worker production. | Single-worker documented for now. Decide the store. | Open |
| R08 [A5] | Audit actor column: `disable_user_account` discards who did it; needs a schema change for attribution. | Actor recorded where the schema allows. Decide the schema change. | Open |
| R09 [A3] | Password-policy rules beyond min-8: no common-password check. | Min 8 chars only. Supervisor confirms the rules. | Open |
| R10 [D12] | LICENSE file missing: no licence chosen for the repo. | No LICENSE file. Sohail/supervisor picks one. | Open |
| R11 [M24/T31] | Deferred M3 items: `list_valid_price_bars` negative test missing; the golden calculator lived only in ephemeral `/tmp`. | — | Done 2026-12-09: negative test added (`test_list_valid_price_bars_refuses_unvalidated_bars`, commit `225464a`); calculator committed to `backend/tests/golden/m3_golden_calc.py` with references updated (commit `c5bce63`). |
| R12 [P10] | Thresholds to config: the 400-day staleness threshold and duplicated constants now live in one shared constant; moving them to config needs a supervisor decision (rule 10: thresholds belong in config, not code). | Shared constant now; config move later on decision. | Open |

## 8. Step 7 decisions (D0–D6) — settled in the build, open for confirmation

Recorded in `specs/m5-peers/spec.md` and in section D of the handover decisions
list (D22). What Step 7 settled: the scope is FR-7 + FR-8 as worded in the SRS
(D0); peers are suggested from the target company's sector as stored on its
Company record, ordered by company id, and the caller supplies the final peer
list (D1); the minimum peer count for a meaningful median is 3 (D2); peers
are compared on the same `period_end` where available, otherwise on the
latest available period, with `fiscal_year_mismatch_flagged` set whenever a
peer's fiscal year-end month, matched period end, or market-data date differs
from the target's (D3); a metric reports `not_comparable` when its M3 status
is not `computed` for the target or for a peer (D4); persistence is a new
`PeerComparison` row per run under a new snapshot id, never an edit, with
EXISTS read-back (D5); the API is `suggest_peers` / `compare_peers` /
`compare_and_persist_peers` / `list_latest_comparison` plus three
`/api/v1/peers` endpoints (D6). No new migration was needed (Step 1
`peer_comparisons` table). The Step 1 `PeerComparison` contract carries no
target-value or difference field, so both are recorded in the Evidence
inputs instead.

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| D22 | Minimum peer count for a meaningful median (Step 7, D2): is 3 the right minimum, or a different number? | `MIN_PEERS = 3` in `backend/app/modules/m5_peers/domain/comparison.py`, marked `TODO(supervisor)`; below 3 every metric reports `insufficient_peers` with the count named. | Open — provisional value in code |
| D21 | Gap handling (Step 6 verification, reused by Step 7): peer period matching uses the previous-available reading — a peer with no result at the target period is matched on its latest available period, with the mismatch flagged. Confirm whether a gap must break the match instead. | Built as previous-available; no adjacency check. | Open |
| D14 | Period matching (Step 6, reused by Step 7): M5 matches metric results by `period_end` only; annual and quarterly filings sharing one period-end date are not distinguished. | Annual 10-K data used; no such collision in the test data. | Open |

## 9. Step 8 decisions (D0–D6) — settled in the build, open for confirmation

Recorded in `specs/m6-evidence/spec.md` and in section D of the handover decisions
list (D23–D29). What Step 8 settled: the scope is FR-9 + FR-10 as worded in the SRS,
no report section beyond the SRS (D0); the report shape is the new shared contract
`CompanyReport` in `backend/app/contracts/report.py` — four sections in fixed order
(metrics + trends, findings, peer comparison, data-quality information), each section
with status/reason/rows, per-figure entries reusing `MetricResult` / `RiskFinding` /
`PeerMetricComparison` with their Evidence, figure ids `metric:{id}:{period}` /
`finding:{rule}` / `peer:{id}` (D1); provenance completeness is stored-with-gaps-listed
— a figure with missing or incomplete provenance is listed in the data-quality section,
never silently filled in (D2); one completed report is one new snapshot id plus one row
in a new `reports` table (migration `0004_m6_reports`) — the prompt's no-new-migration
proposal is not implementable because no existing table can hold an assembled report
(D3); the evidence view looks a figure up by report id + figure id (D4); the report
carries tables plus chart-ready series (periods + values + labels per metric), no
charting library picked, B8 stays open (D5); the API is `build_report` /
`build_and_persist_report` / `list_latest_report` / `get_figure_evidence` plus three
`/api/v1/evidence` endpoints (D6). The completeness check compares evidence results
to figure values as values at the stored NUMERIC(20,6) precision, not as strings
(D29).

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| D23 | Report shape (Step 8, D1): is the report the new shared contract `backend/app/contracts/report.py` with four sections in fixed order and per-figure entries reusing the M3/M4/M5 contracts? | Built as proposed in the Step 8 spec. | Open |
| D24 | Provenance completeness (Step 8, D2): is an incomplete report stored with its gaps listed, or refused outright? | Stored-with-gaps-listed; gaps in the data-quality section, never silently filled in. | Open |
| D25 | Report persistence (Step 8, D3): one report = one new snapshot id + one row in a new `reports` table (migration `0004_m6_reports`). The prompt's no-new-migration proposal is not implementable — no existing table can hold an assembled report. | Built with the new table; no applied migration edited. | Open |
| D26 | Evidence view (Step 8, D4): lookup by report id + figure id. | Built as proposed in the Step 8 spec. | Open |
| D27 | Chart-ready series (Step 8, D5): periods + values + labels per metric; no charting library picked. | Built as proposed; B8 stays open. | Open |
| D28 | API shape (Step 8, D6): endpoint paths under `/api/v1/evidence`. | Built as proposed in the Step 8 spec. | Open |
| D29 | Evidence-result precision (found by the Step 8 integration tests): M3/M5 Evidence results carry the full-precision computed value while the stored figure is NUMERIC(20,6), so the strings never match exactly (for example evidence `0.1111111111...` vs stored figure `0.111111`). Should M3/M5 quantize evidence results to the stored precision at build time so the strings match exactly? | M6 compares them as values at the stored precision; no M3/M5 code changed. | Open |

## 10. Step 9 decisions (D0–D6) — settled in the build, open for confirmation

Recorded in `specs/m7-explain-verify/spec.md` and in section D of the handover decisions
list (D30–D36). What Step 9 settled: the scope is FR-11 + FR-13 + FR-14 as worded in the
SRS, FR-12 belongs to Step 10 / M8 (D0); the explanation shape is the existing shared
contract `VerifiedExplanation` in `backend/app/contracts/assistant.py` plus two new shapes
in the same file (`ExplanationStatement`, `LlmCallRecord`) and the `notice_key` field —
no new contract file (D1); the verifier checks every numerical statement against an
Evidence result at the stored NUMERIC(20,6) precision (D29 rule) and every evaluative
statement against a finding id + label, causal claims need the hypothesis flag and are
prefixed "Hypothesis: ", unsupported claims are blocked (removed, recorded) (D2); any
blocked claim switches the whole answer to the deterministic template built from the
evidence, and explanations are generated on demand, not stored — no new migration
(D3); out-of-scope requests are declined with an explanation of what the system can
answer, no redirect target invented (D4); the FR-14 notice is the shared translatable
string `app.educationalNotice` (en + ur, already present), carried on every explanation
as `notice_key` (D5); the API is `explain_finding` / `explain_report` /
`verify_statements` plus three `/api/v1/explain` endpoints (D6). The template and
decline texts are English-only in this step; their Urdu wording is D36. Found by the
Step 9 integration tests: strict-mode `UtcDatetime` rejected ISO datetime strings, so
a contract carrying a timestamp could never arrive over JSON — `value_types.py` now
parses ISO strings (FastAPI validates bodies in python mode), mirroring the existing
`StrictDecimal` JSON handling; the naive-datetime rejection still applies.

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| D30 | Explanation shape (Step 9, D1): is the explanation the existing shared contract `VerifiedExplanation` plus `ExplanationStatement` and `LlmCallRecord` in `backend/app/contracts/assistant.py`, with the `notice_key` field — and no new contract file? | Built as proposed in the Step 9 spec. | Open |
| D31 | Claim verification (Step 9, D2): number match at NUMERIC(20,6) as values (D29 rule); evaluative match by finding id + label; causal claims need the hypothesis flag and are prefixed "Hypothesis: "; unsupported claims blocked (removed, recorded). Is any blocked claim the right trigger to replace the whole answer with the fallback, rather than showing the remaining verified statements? | Built as proposed: any blocked claim switches the whole answer to the deterministic template. | Open |
| D32 | Deterministic fallback + persistence (Step 9, D3): explanations generated on demand, not stored — no new migration, no new table. | Built with no persistence; no applied migration edited. | Open |
| D33 | Scope-guard decline wording (Step 9, D4): is the decline text ("I can explain the figures and findings in this company's analysis, using only the verified evidence. I don't give buy, sell or hold advice, price predictions, or personal advice.") the right wording, and is declining with no redirect target acceptable? | Built as proposed in the Step 9 spec. | Open |
| D34 | FR-14 notice ownership (Step 9, D5): is the notice owned as the shared translatable string `app.educationalNotice` (en + ur), carried on every explanation as `notice_key`? | Built as proposed; Step 11 renders it. | Open |
| D35 | API shape (Step 9, D6): endpoint paths under `/api/v1/explain` (`POST /companies/{id}/findings/{rule_id}`, `POST /companies/{id}/reports`, `POST /verify`). | Built as proposed in the Step 9 spec. | Open |
| D36 | English-only template/decline text (Step 9): the deterministic fallback templates and the scope-guard decline text are English-only in this step. What is the Urdu wording for each? | English text in the domain layer (`TODO(supervisor)`); translation is one change per text. | Open |

## 11. Step 10 decisions (D0–D7) — settled in the build, open for confirmation

Recorded in `specs/m8-assistant/spec.md` and in section D of the handover decisions
list (D37–D44). What Step 10 settled: the scope is FR-12 + FR-13 + FR-16 + FR-17
(assistant's part: answers in EN + UR) as worded in the SRS; FR-15 and FR-18 belong to
Step 11 / M9 and the full UI language switch belongs to Step 11 (D37); question
classification is deterministic (plain keyword/intent rules, no model decides routing)
with intents metric / finding / comparison / definition / summary / unmatched, metric
names from the 26 catalogue names + aliases + ids, longest phrase first, Urdu intent
words, period from a 4-digit year or latest (D38); every number carries metric, period,
formula and source in the text and in `cited_evidence`, the answer shape is the existing
`VerifiedExplanation` plus `AssistantAnswer` and `AssistantHistoryEntry` in
`backend/app/contracts/assistant.py` (no new contract file), every intent's answer is a
deterministic M8 draft verified by M7 `verify_statements`, M7's `explain_report` /
`explain_finding` are used for the scope guard only because their drafts do not cite
metric, period, formula and source in the text, and comparison peers are named in the
request else the first 3 suggested by M5 (D22's `MIN_PEERS = 3`) (D39); the scope guard
is called for every question through M7's `explain_report` before any other load, the
decline text is M7's (D33), and one discarded generation per question is the accepted
cost of reusing the guard through `api.py` only (D40); history is persisted per user in
a new table `assistant_history` (migration `0005`), one immutable append-only row per
ask, readable only by its owner, login required, kept until the account is deleted (FK
cascade), list `limit` default 20 / max 100 / `offset` default 0 (D41); speech sits
behind adapter interfaces with deterministic fake implementations (fixed canned
transcript in, the same verified text out, marked for speech, no audio bytes), no
provider chosen, voice changes no answer content (D42); per-request language (`en`
default, `ur` on request, default from the user's M11 `language_preference`), answer
templates in `domain/templates.py` en + ur, numbers/tickers/formulas/sources unchanged,
the Urdu wording of the M7 fallback/decline texts (D36) is drafted in the spec and
marked `TODO(supervisor)`, and dynamic reason text stays in English inside Urdu
sentences (D43); the API is `ask_question` / `ask_question_by_voice` / `list_history` /
`get_history_entry` plus four endpoints under `/api/v1/assistant`, login gate on all
four per FR-19.9 (D44).

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| D37 | Scope (Step 10, D0): FR-12 + FR-13 + FR-16 + FR-17 (assistant's part: answers in EN + UR) as worded in the SRS; FR-15 and FR-18 belong to Step 11 / M9; the full UI language switch belongs to Step 11. | Built as proposed in the Step 10 spec. | Open |
| D38 | Question classification (Step 10, D1): deterministic classifier (plain keyword/intent rules, no model decides routing); intents metric / finding / comparison / definition / summary / unmatched; metric names from the 26 catalogue names + aliases + ids, longest phrase first; Urdu intent words; period from a 4-digit year or latest. | Built as proposed in the Step 10 spec. | Open |
| D39 | Cited answers (Step 10, D2): every number carries metric, period, formula and source in the text and in `cited_evidence`; answer shape is the existing `VerifiedExplanation` plus `AssistantAnswer` and `AssistantHistoryEntry` in `backend/app/contracts/assistant.py`, no new contract file; every intent's answer is a deterministic M8 draft verified by M7 `verify_statements`; M7's `explain_report` / `explain_finding` used for the scope guard only; comparison peers named in the request else the first 3 suggested by M5 (D22's `MIN_PEERS = 3`). | Built as proposed in the Step 10 spec. | Open |
| D40 | Scope-guard wiring (Step 10, D3): M7's scope guard called for every assistant question through M7's `explain_report` before any other load; decline text is M7's (D33); one discarded generation per question is the accepted cost of reusing the guard through `api.py` only; no new guard logic in M8. | Built as proposed; when a real provider is chosen, M7 should expose the guard as its own api function so M8 stops paying for it. | Open |
| D41 | History (Step 10, D4): questions + verified answers persisted per user in a new table `assistant_history` (migration `0005`), one immutable append-only row per ask, readable only by its owner, login required (M11); retention kept until the account is deleted (FK cascade); history list `limit` default 20, max 100, `offset` default 0. | Built as proposed in the Step 10 spec. | Open |
| D42 | Voice (Step 10, D5): speech behind adapter interfaces with deterministic fake implementations (fixed canned transcript in, the same verified text out, marked for speech, no audio bytes); no provider chosen, no real STT/TTS; voice changes no answer content. | Built as proposed in the Step 10 spec. | Open |
| D43 | Languages (Step 10, D6): per-request language (`en` default, `ur` on request; default from the user's M11 `language_preference`); answer templates in `domain/templates.py` en + ur; numbers, tickers, formulas and source names unchanged; Urdu wording of the M7 fallback/decline texts (D36) drafted in the spec, marked `TODO(supervisor)`; dynamic reason text stays in English inside Urdu sentences. | Built as proposed in the Step 10 spec. | Open |
| D44 | API shape (Step 10, D7): `ask_question` / `ask_question_by_voice` / `list_history` / `get_history_entry` on `m8_assistant/api.py`, plus four endpoints under `/api/v1/assistant` (ask, voice, history list, history entry); login gate on all four per FR-19.9. | Built as proposed in the Step 10 spec. | Open |

## 12. Step 11 decisions (D0–D8) — settled in the build, open for confirmation

Recorded in `specs/m9-interface/spec.md` and in section D of the handover decisions
list (D45–D58). What Step 11 settled: the scope is FR-15 + FR-17 + FR-18 + FR-20 +
FR-21 as worded in the SRS; FR-1/FR-3/FR-9/FR-10/FR-14 are displayed backend
features, not new work (D45); the 8 screens in the spec table — cover, documentation,
search, analysis dashboard, report, evidence, assistant, account — web and mobile
(D46); charts are plain SVG (web) / plain views (mobile) from M6 `chart_series`, no
new dependency, null periods are gaps, never interpolated; no charting library or E2E
framework chosen (ADR-0012 OPEN, B8 stays open) (D47); the existing i18n switch + RTL
helpers extended to every screen, all new strings en + ur, numbers/tickers/formulas/
sources unchanged (D48); the neutral icon set only (chart, table, document, search,
home, book, user, back, microphone, play, stop), proven by audit tests (D49); the
cover page is public with project information, how it works, limits and the
educational notice, deep analysis behind login with a clear redirect message (D50);
the documentation section renders the repo's 26 formulas + 8 risk rules plus
how-it-works and limits, from the repo docs, in EN + UR, public (D51); voice screens
are wired to the M8 voice endpoints, the spoken answer shown is the API's verified
text, controls record/stop, play answer, transcript shown (D52); wireframes are drawn
from the built screens and stored with the step's docs, never invented (D53). Found
during the build: the analysis / risk / peers / evidence / explain read endpoints do
NOT require login on the backend — only the M8 assistant endpoints and history do —
while FR-19.9 says login is required for deep analysis; this step enforces the gate
in the UI only (D54); mobile voice recording needs a native recording library, not
chosen — the mobile record control states recording is not available in this build,
with the reason, and mobile has no native audio playback either, so its Play button
shows the not-available-speech message (D55); mobile register / reset / verify /
profile screens stay web-only for now, mobile is sign-in only (D56); the Urdu wording
of the documentation catalogue (formulas + risk rules) is drafted in this step, marked
`TODO(supervisor)` (D57); the mobile API base URL dev default
`http://127.0.0.1:8000` is a placeholder for the emulator, the production value is
`TODO(supervisor)` (D58). The roadmap items "FR-20 approval + build order" (B6) and
"React Native confirmation" (B7) stay open.

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| D45 | Scope (Step 11, D0): FR-15 + FR-17 + FR-18 + FR-20 + FR-21 as worded in the SRS; FR-1/FR-3/FR-9/FR-10/FR-14 are displayed backend features, not new work. B6/B7 stay open. | Built as proposed in the Step 11 spec. | Open |
| D46 | Screen list (Step 11, D1): 8 screens — cover (public), documentation (public), company search (login), analysis dashboard (login), report view (login), evidence view (login), assistant (login), account (existing AuthWorkspace web; mobile login screen only). | Built as proposed in the Step 11 spec. | Open |
| D47 | Charts (Step 11, D2): plain SVG (web) / plain views (mobile) from M6 `chart_series`, no new dependency; null = gap, never interpolated; no charting library or E2E framework chosen (ADR-0012 OPEN, B8 stays open). | Built as proposed in the Step 11 spec. | Open |
| D48 | Language + RTL (Step 11, D3): existing i18n switch + RTL helpers extended to every screen; all new strings en + ur; numbers, tickers, formulas, sources unchanged. | Built as proposed in the Step 11 spec. | Open |
| D49 | Icons (Step 11, D4): neutral set only — chart, table, document, search, home, book, user, back, microphone, play, stop; no robot, sparkle, magic-wand, brain or AI-badge anywhere, proven by audit tests. | Built as proposed in the Step 11 spec. | Open |
| D50 | Cover page (Step 11, D5): public, project info + how it works + limits + educational notice; deep analysis behind login with a clear redirect message. | Built as proposed in the Step 11 spec. | Open |
| D51 | Documentation (Step 11, D6): 26 formulas + 8 risk rules + how-it-works + limits, from the repo docs, EN + UR, public. | Built as proposed in the Step 11 spec. | Open |
| D52 | Voice screens (Step 11, D7): wired to the M8 voice endpoints; spoken answer shown is the API's verified text; controls record/stop, play answer, transcript shown. | Built as proposed in the Step 11 spec. | Open |
| D53 | Wireframes (Step 11, D8): drawn from the built screens, stored with the step docs (`specs/m9-interface/wireframes.md`), never invented. | Built as proposed in the Step 11 spec. | Open |
| D54 | Backend login on read endpoints (found in Step 11): the analysis / risk / peers / evidence / explain read endpoints do NOT require login on the backend — only the M8 assistant endpoints and history do. FR-19.9 says login is required for deep analysis. Is the UI gate enough, or must the backend require login on those read endpoints too? | Gate enforced in the UI only; backend unchanged. **Decider changed 2026-12-11 (Sohail): the TEAM decides this — the supervisor helps only with critical and important decisions.** | Open — team |
| D55 | Mobile voice recording + playback (Step 11): mobile voice recording needs a native recording library, not chosen — the mobile record control states recording is not available in this build, with the reason. Mobile VoicePanel also has no native audio playback; its Play button shows the not-available-speech message. Which native audio library should be chosen for recording and playback? | Record control states unavailability with the reason; typed + spoken-answer path works. | Open |
| D56 | Mobile auth screens (Step 11): mobile register / reset / verify / profile screens stay web-only for now; mobile is sign-in only. | Mobile sign-in only. | Open |
| D57 | Urdu documentation wording (Step 11): the Urdu wording of the documentation catalogue (formulas + risk rules) is drafted in this step. Is it correct? | Drafted wording in `packages/i18n/src/ur.json`, marked `TODO(supervisor)`. | Open |
| D58 | Mobile API base URL (Step 11): the mobile API base URL dev default `http://127.0.0.1:8000` is a placeholder for the emulator. What is the production value? | Placeholder default in `mobile/src/api/apiClient.ts`, marked `TODO(supervisor)`. | Open |

## 13. Step 12 decisions (D59–D64) — found by the evaluation, open for confirmation

Recorded in `docs/05-quality/evaluation-report.md` and in section D of the handover decisions
list (D59–D64). Step 12 builds nothing new; it measured the whole system against NFR-1–NFR-10
and found these gaps. Each one is an open finding, not a hidden TODO.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D59 | API-key issue/revoke endpoint (found in Step 12, NFR-5): the API-key hash/verify helpers pass, but no issue/revoke endpoint exists, so FR-22.4 "revocable" has no endpoint. Is an endpoint needed, or is revocation handled another way? | Helpers exist in `app/core/security.py`; no endpoint. | Open |
| D60 | Open-LLM comparison baseline (Step 12, NFR-3 leg 3): which provider, model + version, decoding settings and budget for the baseline run? The comparison is BLOCKED until this is chosen. | Protocol written in `docs/05-quality/open-llm-comparison-protocol.md`; no baseline run. | Open |
| D61 | User-study participants (Step 12, NFR-6): who recruits the 10–15 target users, and when does the study run? The study is BLOCKED until this is arranged. | Protocol written in `docs/05-quality/user-study-protocol.md`; no study run. | Open |
| D62 | Production HTTPS/TLS termination (found in Step 12, NFR-5): production TLS is not configured in the repo (`AUTH_COOKIE_SECURE` defaults false for local HTTP dev). How is TLS provided in production? | Local dev uses HTTP; SEC calls are HTTPS. | Open |
| D63 | Backup/restore + rollback + staging (Step 12, NFR-4 F08–F10): there is no backup/restore code, no rollback run and no staging environment. What is the backup schedule, how is a broken release rolled back, and where is staging? (The backup schedule is already B13.) | No backup/restore code; no staging environment. | Open |
| D64 | Docker check on the Mac (Step 12, NFR-7): Docker is not installed on this VM, so the container start was never run. Who runs `docker compose up` on the Mac, and when? | Commands in `docker-compose.yml`; run pending on the Mac. | Open |

## 14. Agent Review Team 2026-12-09 (second pass) — developer findings / decisions (D-M01–D-M17)

From `REVIEW-2026-12-09-TRIAGE-2.md` ("MAJOR — developer finding / decision /
remaining"). These were not fixed in the review loop because each one changes
behaviour, needs a supervisor number, or needs a decision outside the loop.
Each row is keyed by its triage ID (D-M01…D-M17); where an item is already
tracked under another ID, that ID is named.

| # | Decision | Fallback / state | Status |
|---|---|---|---|
| D-M01 | M1–M7 read/write endpoints have no login gate (only M8/M11 enforce `require_current_user`). FR-19.9/FR-20.2 vs public-read design. | Read endpoints ungated on the backend, gate enforced in the UI only. | Open — same question as R01/D54; **decider changed 2026-12-11 (Sohail): the TEAM decides this — the supervisor helps only with critical and important decisions** |
| D-M02 | No rate limiting on the public API: no middleware, `public_api.requests_per_minute` null, `SlidingWindowRateLimiter` unwired outside M11. | Only M11 auth endpoints are limited; no limit number invented. | Open — TODO(supervisor); see `docs/03-design/api.md` |
| D-M03 | API-key helpers (generate/hash/verify) defined but never enforced; FR-22.3 promises API keys. | Helpers exist in `app/core/security.py`; no endpoint. | Open — same question as D59 |
| D-M04 | DevEmailSender is the only email adapter and sends nothing — password-reset / email-verification tokens are never delivered without a real provider. | Tokens logged to the console only when the local-dev opt-in is on. | Open — TODO(supervisor); no provider invented |
| D-M05 | No per-IP-only login/register bucket (`rate_limiter` keys only IP+email); credential stuffing across many accounts evades the limit. | IP+email buckets only. | Open — TODO(supervisor); needs confirmed numbers |
| D-M06 | Password policy is min-8 only; "password" / "12345678" pass. | Min 8 chars only. | Open — same question as R09; supervisor confirms the rules, do not invent a policy |
| D-M07 | No LICENSE file at the repo root. | No LICENSE file. | Open — same question as R10; Sohail/supervisor picks one, do not invent one |
| D-M08 | Docker compose up never run anywhere. | Never run; no Docker on this VM. | Open — same question as D64 |
| D-M09 | Urdu Docs screen largely English (26 formula names/formulas/examples + 8 rule names/sources untranslated). | Drafted English wording shown. | Open — same question as D57; TODO(supervisor) |
| D-M10 | M5 `compare_peers` recomputes all metrics instead of reusing persisted metric results. | Fresh recompute as built. | Open — reuse-persisted is a semantic change (fresh vs stored results) |
| D-M11 | M4 `evaluate_rule` runs a full M3 recalculation for one rule. | Full recalculation as built. | Open — selective per-rule loading is a bigger refactor |
| D-M12 | `POST /validation/all` is an unbounded synchronous batch. | As built. | Open — same question as R04 (pass-1 M20) |
| D-M13 | `ingest_company` always fetches SEC submissions + facts + 5y prices, even when already ingested. | Always fetches as built. | Open — conditional/ETag fetching is a freshness design decision |
| D-M14 | Register returns 409 `email_exists`, revealing registered emails, while reset hides existence. | 409 stays. | Open — same question as R05 (pass-1 M3) |
| D-M15 | `VoiceAskRequest.audio_base64` (M8, FR-16) has no max-length bound. A 256/1000-char cap would reject real MediaRecorder audio (base64 of even a short recording is far longer). | Unbounded as built (`min_length=1` only). | Open — needs a max-recording-length product/supervisor decision before any bound is set; do not invent one |
| D-M16 | M01 period-type family (M3/M5/M6): `MetricResult` has no `period_type` field, the `metric_results` table has no such column, and `ChartSeries` has none. M3 trend re-derivation groups by `metric_id` only and orders by `period_end`; M5 peer matching matches by `period_end` only (first result wins on an annual/quarterly collision); M6 chart series sort by `period_end` only. So a quarterly value can become the "previous" for an annual trend, be answered as the annual figure in peer matching, or share a chart line with annuals. The M8 assistant path works around it by recovering period_type from Evidence inputs. The engine already groups by period_type at calc time. | Read-time paths lose period_type as built; M8 workaround covers the assistant path only. | Open — end-of-project session / supervisor. Full fix needs `period_type` on `MetricResult` + a new migration + an M5 tie-break + an M6 chart-series field; a schema/contract change, do not do unilaterally |
| D-M17 | M05 evidence-input duplication (M3): `_evidence_inputs` copies the full current+prior statement dicts into every `MetricResult`'s Evidence, so the same statement data is stored once per metric. | Duplicated as built. | Open — end-of-project session. Full fix needs per-formula input attribution (a refactor of inputs/engine/outcome + formula modules); recorded, not fixed in the review loop |

## 15. Agent Review Team 2026-12-09 (Round 2) — QA decisions (R2-01…)

From `REVIEW-2026-12-09-TRIAGE-2.md` ("QA merge — Mac Docker report", BUG-003).
Recorded here because the fix ships a seeded mapping the team/supervisor
must confirm and extend; nothing further is invented.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| R2-01 [BUG-003] | SEC SIC description → canonical sector mapping at ingestion (`config/sic_sectors.yaml`): only the 3 QA-verified descriptions are seeded (Electronic Computers, Semiconductors & Related Devices, Services-Prepackaged Software → Technology); the raw description is preserved in `external_ids["sic_description"]`; unmapped descriptions fall back to exact match (the raw description is stored as the sector). Who confirms the 3 seeded mappings and extends the mapping for the full 30-company set? | Seeded with 3 mappings only; no further mappings invented. Companies ingested before the mapping keep their granular stored sector until re-ingested. | Open — team/supervisor confirmation |

## 16. Frontend v3 rebuild 2026-12-10 (D65–D71)

From Sohail's brief `FRONTEND-DESIGN-PROMPT-v3-2026-12-10`. The brief
supersedes the Step 11 interface where it conflicts; the v3 web frontend
replaces the Step 11 web screens. Mobile keeps its Step 11 screens.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D65 | Altman Z market variant (Sohail's question, 2026-12-09): Altman's weights (1.2, 1.4, 3.3, 0.6, 1.0) were fitted to US manufacturers in 1968; other markets (especially emerging markets like PSX) have Altman-published variants. US version everywhere, or a market-specific version per market? | US 1968 version as built (MET-025); no sample data — v3 screens render "Not available" where a market variant is undecided. **Decider changed 2026-12-11 (Sohail): the TEAM decides this — the supervisor helps only with critical and important decisions.** | Open — team |
| D66 | B8 decided-by-brief: Recharts (charts), TanStack Table (tables), Playwright (E2E smoke tests). B8 was open. | Installed and used per the brief; recorded as decided-by-brief. | Open — supervisor confirmation |
| D67 | No-backend v3 screens render "Not available" naming the missing source (Sohail's correction 2026-12-10 — no sample data anywhere): fair-value scenarios, analyst-ratings counts, 13F ownership, Form 4 insiders, FRED macro, sector moves, risk meter, watchlist-vs-index. No backend exists for any of these (M1 ingests SEC EDGAR filings only; no price provider yet). | Client throws not-available; each screen renders "Not available" + one plain sentence naming the missing source + Retry. New backend scope. | Open — backend scope for the end of the project |
| D68 | Brief API contract (§9: `/api/v1/companies`, `/market`, `/assistant/ask`, `/analyses`, `/auth/*`, tickers) vs built backend (module paths, company UUIDs). | Client adapts the brief's contract shapes to the real backend endpoints and invents no endpoints. | Open — backend-alignment work for the end of the project |
| D69 | Per-area scores (Value/Quality/Growth) + fair-value model are not in the SRS's 26 formulas, and no backend computes them. | Those sections render "Not available" naming the missing source until the backend defines them. | Open — SRS wording + supervisor confirmation |
| D70 | Mobile keeps Step 11 screens; the v3 rebuild is web only. Mobile v3 alignment is future work. | Mobile unchanged; no existing i18n key removed or renamed in the v3 work. | Open — future work |
| D71 | Footer notice wording: the brief's footer is "Educational research tool, not investment advice." but the shared i18n value `app.educationalNotice` (web + mobile) is "Educational decision-support tool only — not regulated investment advice." | The v3 App footer uses the existing shared value; the brief's wording is not used anywhere yet. Changing the shared value breaks 5 mobile tests that assert the old text. | Open — align wording across web and mobile at the end of the project |

## 17. Agent Review Team pass 3 — developer findings (D72–D79)

From `REVIEW-2026-12-10-TRIAGE-3.md` (pass 3, HEAD `64600f1`). These are
feature or backend-scope findings that are not small fixes; each is recorded
here for the end-of-project session instead of being built in the review loop.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D72 | Peers question bar (brief §3): the bar should answer with a set of number lines, one per company, in place. As built it navigates to the Assistant chat with the question instead. | The question opens the Assistant chat with the question; no in-place number-line answer exists. | Open — feature work for the end of the project |
| D73 | PDF export: the brief requires `GET /api/v1/analyses/{id}/pdf`, but no backend endpoint exists. As built, export is `window.print()` only (with a print stylesheet, M-P3-14). | Export uses the browser print path; no backend PDF endpoint. | Open — backend scope for the end of the project |
| D74 | Search figure line + verified-only fan-out need a batch figures / verified-status endpoint (or a verified flag on the search response). | Search rows show an explicit "figures not available for this result" note (m-P3-14); the verified-only fan-out is capped (M-P3-10). No batch endpoint. | Open — backend scope for the end of the project |
| D75 | Voice recording cap value: what is the maximum recording duration and audio size? The mechanism (stop timer + pre-encode size check, m-P3-34) uses a PROVISIONAL 120 seconds / 5 MB. | PROVISIONAL 120 seconds / 5 MB, marked PROVISIONAL in code, pointing at this decision. | Open — supervisor confirmation |
| D76 | Docs risk-rule threshold values need a backend config endpoint to show the actual numbers. CONFIRMED 2026-12-10 (Round 1, F2): no endpoint exposes the thresholds (the m4_risk router has only run + findings; the config/risk_rules.yaml thresholds are null/provisional). | The docs screen shows "Config value, provisional — not final yet." with no number until an endpoint is built. | Open — backend scope for the end of the project |
| D77 | Ingest market/exchange derivation: how is market/exchange derived for an ingest? Do not invent market data. PARTLY CONFIRMED 2026-12-10 (Round 1, F2): market_code is derivable from the company record (m-P3-43 uses it); market_name / currency / exchange_mic / exchange_name exist nowhere the client can read, so exchange derivation still needs this decision. | The client sends market_code from the searched record and lets the backend apply its IngestionRequest defaults for the rest; exchange derivation still needs this decision. | Open — backend scope for the end of the project |
| D78 | Chart trail period labels: the peers response carries no periods, so the trail cannot show real years. Do not invent years. CONFIRMED 2026-12-10 (Round 1, F1): the peers response carries no period labels (getPeers; the backend chart_series carries bare numbers only). | Trail points render by position with no invented years until the backend carries periods. | Open — backend scope for the end of the project |
| D79 | Company screen summary on mount: the M-P3-09 fix (Round 2) removed the /explain rebuild POST from the mount, so the web company screen now shows deterministic summary lines built from the already-fetched report instead of the LLM-written explanation. Mobile still calls /explain on demand. Bring the LLM explanation back on the web mount (reintroducing the rebuild POST + LLM call), or keep the deterministic summary? | Deterministic lines from the fetched report; the verifier badge holds by construction (every line quotes a fetched figure verbatim). The /explain endpoint still exists. | Open — product decision for the end of the project |

## 18. Merge of origin/main acef153 (Python 3.12 lock + frontend updates) — developer finding (D80)

Sohail's Mac commit `acef153` (2026-12-10) merged into review pass 3 (HEAD `a7ad86c`) as merge commit `a2d9988`, with fix commits `4f25f00`, `9202ee1`, `f3a9387` on top. All 32 pass-3 MAJOR fixes survived; the Mac's theme/CSS/component changes survived where they did not break a review fix.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D80 | Ingest by ticker must not hard-code a market: the Mac's `ingestCompanyByTicker` (acef153) ingested by ticker alone with hard-coded US market values (`market_code: "US"`, `market_name: "United States"`, `currency: "USD"`, `exchange_mic: "XNAS"`), undoing D77 (market comes from the searched company record, never a literal) and breaking the universal/market-independent rule. | Rewired in the merge (commit `4f25f00`): the function now resolves the company first via `resolveBackendCompany(ticker)` (exact-ticker match, no silent fallback) and then calls the 2-arg `ingestBackendCompany(company, ticker)`; the hard-coded market values were dropped. The function has no callers and no tests. | Open — confirm at the end of the project that ingest always derives market from the company record, never a literal |

## 19. New supervisor decisions added by Sohail, 2026-12-11 (D81–D83)

D81 and D82 are new scope beyond the proposal, so the supervisor decides
them; D82 may also need a data-agreement cost decision. Nothing is built
for either item and no data source is chosen. D83 is different: voice is
a panel requirement (FR-16), not new scope, but the real voice models
still need supervisor approval; the voice screens and endpoint are built
against fake adapters.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D81 | FinBERT headline tone (Sohail, 2026-12-11): news headlines get a small tone tag — Positive / Negative / Neutral — so a non-expert can scan quickly. Display only. The hard line: the tag never becomes a score, never enters any formula, risk rule, peer comparison or assistant answer. It's labelled "headline tone", never "sentiment score". FinBERT runs locally, so cost is zero. Before it could ship, its accuracy is tested on hand-labelled headlines and reported honestly — if it's poor, it doesn't ship. Two blockers: news itself is new scope (not in the proposal), and a licensed news source still has to be chosen and checked. | Nothing built; not in the proposal; no code, no news source chosen. | Open — supervisor decision (new scope) |
| D82 | New country adapter (Sohail, 2026-12-11): one adapter per market into the same common model. The engines — metrics, risk, peers, evidence, verifier, assistant — never change. Steps: pick the market, check the official filing source's licence, map statements to the common model, keep the local currency (never silently convert), load 5 pilot companies, run the same hand-checked tests, then the full set. PSX first: no licensed feed exists for us, so the honest proof is 5 companies from public annual reports through the same system. A full PSX version needs a data agreement — that's a supervisor and cost decision. | Nothing built; not in the proposal; no code, no data source chosen. | Open — supervisor decision (new scope / possible data-agreement cost) |
| D83 | Voice models for FR-16 (Sohail, 2026-12-11; panel requirement, not new scope): approve free voice models so voice runs on real models instead of the current fake adapters. Speech-to-text options, not a final pick: Groq Whisper free as primary candidate, Cloudflare Workers AI Whisper or local Whisper as alternatives; language pinned from the user's English/Urdu selection, transcript shown for editing before sending. Text-to-speech options: browser `speechSynthesis` where a device Urdu voice exists, Piper local `ur_PK` voice, or Microsoft Azure Speech free F0 `ur-PK` neural voices, reading only the final verified answer text, sentence by sentence. The unofficial `edge-tts` route only with explicit supervisor acceptance (no supported API, licence, or quota found — largest terms risk). Cost zero for the FYP; every voice call logs provider, model/voice, audio seconds or characters, latency, and shadow cost; a paid voice service only if the project goes beyond the FYP. Disclosure: on a cloud route voice audio is sent for transcription under the provider's free-tier terms (Groq: no training, possible logs up to 30 days; Cloudflare: zero retention, no training) and on the Azure route answer text is sent to Microsoft (no training; no storage with logging disabled); local/on-device routes keep audio and text on the machine. No personal user data is sent; stated in the thesis. Honest limits: Urdu transcription is error-prone (roughly 1 word in 4–5 wrong on clean Urdu at the best free model sizes, worse for mixed Urdu-English), so the transcript stays editable and typing always remains available; Windows has no official Urdu system voice, so browser Urdu speech output cannot be promised on every device and must fall back honestly, never reading Urdu with a Hindi or Arabic voice. Accuracy and voice quality measured on a recorded English + Urdu test set and reported as-is. Voice is an input/output channel only — same verified answers, same claim verifier, same scope guard, no new advice path. | Voice screens, editable transcript, voice-output toggle, web SpeechRecognition and MediaRecorder paths, and backend voice endpoint built and tested against fake speech adapters (D42); no real voice model called yet. Mobile native audio library unchosen (D55); provisional cap 120 seconds / 5 MB (D75). | Open — supervisor decision (panel requirement FR-16; free voice models) |

## 20. Frontend v6 rebuild 2026-12-11 (D84–D92)

From Sohail's brief `FRONTEND-DESIGN-PROMPT-v6-2026-12-11.md` (paste
truncated at §12) and his ruling the same day: build the v6 look, keep the
standing rules. Spec/plan/tasks in `specs/frontend-v6/`; backend-gap table
in its spec.md. D84 is Sohail's ruling; D85–D92 are the new scope, gaps and
remainders the build found, recorded for the end of the project.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D84 | **v6 design system supersedes the v3 look; standing rules kept (Sohail's ruling, 2026-12-11):** the sage/cream/serif v6 system (forest sidebar, ticker tape, leaf mark, landing + full auth + legal + mobile alignment, `specs/frontend-v6/`) replaces the v3 dark violet-ink look. Where Sohail's v6 brief clashed with standing rules, the rules won: no sample data and no demo flag anywhere (every figure from the real backend, else fail-closed "Not available" naming the missing source + Retry), no FYP identity in the product UI (no IIUI / F-23-020 / team / supervisor on landing, auth, sidebar, footer or about), and planned macro sources named BLS / BEA / Treasury, never FRED (FRED's API terms ban database storage and LLM use). The brief paste was truncated at §12, so the build follows the brief's tokens, type and signature elements for the rest. Why it matters: A new look must not quietly drop the honesty rules the v3 build was corrected to (no sample data, de-FYP cover, truthful sources). | Built as ruled; v3 look gone from web, mobile tokenised to v6. Confirm the v6 look + kept rules at the end of the project. | Open — v6 / Sohail ruling |
| D85 | **v6 new-scope surfaces and their backend gaps (frontend v6, 2026-12-11):** the v6 brief adds surfaces beyond the SRS screens — landing, Learn (14 lessons from the formula catalogue + glossary), legal pages, About, watchlist, onboarding, notifications bell, saved analyses, market sections and company tabs (valuation/ownership/filings/evidence). The UI is built, but several sections have no backend and render "Not available" naming the missing source: saved list (D67), fair value + Value/Quality/Growth scores (D69), prices/index/sector/heatmap/breadth/earnings (licensed feed, B2), macro table (BLS/BEA/Treasury adapters built 2026-12-12, D95; BEA key-blocked), 13F ownership / Form 4 insiders / analyst counts (no source), headline tone (D81), watchlist/onboarding/notifications (no endpoints, D87), Learn progress (no backend, D87). Why it matters: New surfaces are new scope: each gap is either backend work, a supervisor decision, or a section to trim — the frontend must not invent the data meanwhile. | UI built fail-closed; gaps cross-referenced to D67/D69/B2/D81/D87. Decide per gap: build backend, approve scope in SRS/thesis, or remove the section. | Open — v6 / new scope |
| D86 | **Legal page drafts need review; no contact channel; assistant-history deletion wording (frontend v6, 2026-12-11):** privacy/terms/disclosures describe the system's actual behaviour today (httpOnly session cookie, device storage listed, no personal data to a model, built-in test assistant/voice components, email delivery not connected, delete-account + retained audit log) and carry only a plain last-updated date. They are drafts: team/supervisor review is still needed before any public launch. There is no contact channel anywhere in the product (no contact email or page) for privacy/terms questions. Assistant history rows carry `ondelete="CASCADE"` to the user, but the privacy text does not state that history is deleted with the account — confirm the cascade actually fires on the production database (and SQLite in dev) and add the wording, or state the opposite honestly. Why it matters: Unreviewed legal text, no way to contact the operator, and an unstated history-deletion behaviour are launch risks, not wording details. | Drafts live in the product; no contact channel shown; history cascade exists in the schema, unstated in the text. | Open — v6 / legal |
| D87 | **Onboarding, watchlist, Learn progress and theme are device-state only (frontend v6, 2026-12-11):** onboarding picks/experience/voice-language, watchlist tickers, Learn lesson progress, theme and language live in browser localStorage on this device only, and the UI/legal text says so; the notifications bell honestly shows "not available" and stores nothing. There is no preference/watchlist/progress endpoint, so nothing is faked as account persistence: choices do not follow the user to another device and are not per-account on a shared device. Why it matters: Fake persistence would mislead users; real persistence is backend scope with per-account privacy questions. | Device-only, stated in UI and privacy text; login tokens never in localStorage (httpOnly cookie). Decide: build preference/watchlist/progress endpoints, or keep device-only. | Open — v6 / backend scope |
| D88 | **Delete account has no password re-entry (frontend v6, 2026-12-11):** the backend `DELETE /api/v1/auth/me` takes only a confirm flag, and the Settings UI asks for a confirmation checkbox — the current password is never re-entered. Anyone with an open signed-in session can delete the account. Why it matters: Account deletion is irreversible (audit log retained); re-entering the password is the usual guard against a borrowed session. | Checkbox confirm only, as built. Decide: add password re-entry (backend + UI), or keep confirm-only. | Open — v6 / M11 security |
| D89 | **Verify-email issues no session and has no resend (frontend v6, 2026-12-11):** `POST /api/v1/auth/verify-email` returns the user but sets no session cookie — the success screen says "sign in next" and that is the truth. There is no resend-verification endpoint, so no resend button is shown. Email delivery itself is still not connected (D-M04): the check-email and forgot-password screens state plainly that a verification/reset email may not arrive. Why it matters: A lost/expired verification token currently has no recovery path, and without an email provider the token may never arrive at all. | No session on verify, no resend, honest delivery note. Decide with D-M04: email provider + resend endpoint, or keep token-paste only. | Open — v6 / M11 |
| D90 | **Mobile parity is phase two — exact remainder (frontend v6, 2026-12-11; updated 2026-12-12):** mobile got v6 tokens/theme, bottom tabs, tape and mirrored screens (Market, Peers, Company, Assistant, More, Saved, Learn titles, Sources, Legal, Settings). Since then the macro table is wired on mobile too (Market screen reads `GET /acquisition/macro` with translated reason codes, same as web). Still remainder: native voice recording (no native recording library chosen — the mobile voice panel says recording is not available and offers a typed question with a spoken answer; the backend transcribe endpoint exists and web records), onboarding, command palette/search pill, auth register/verify/forgot/reset screens (login only, as before — D56), landing/cover v6 composition, lesson bodies + check-yourself + device progress, peers sector pills + number lines + watchlist, company tabs/right-rail composition, saved snapshots offline (needs D67 backend), profile edit/delete/admin, theme/language persistence, bundled fonts (D92), true swipe-up evidence bottom sheet, tape auto-scroll animation, splash screen. Readability remainder (2026-12-12, D101; updated same day): figures.plainText.* labels are now wired at every mobile plainBackendText call site, so the replacement wording inside backend prose is localised; the remaining gap is the English metric/rule catalogue names substituted for MET-/RULE- codes inside that prose — localise those names in phase two. Why it matters: FR-15 promises the same system on mobile; the gap must be listed exactly, not implied done. | Mirrored subset + mobile macro built and tested; remainder listed here. Build phase two or record the accepted gap. | Open — v6 / mobile |
| D91 | **Reference image missing — side-by-side test pending (frontend v6, 2026-12-11):** the brief's visual standard `sage-3/company.png` was never supplied, so v6 was built exactly from the brief's tokens, type and signature elements. The side-by-side test (every page next to the reference screenshot) cannot run until Sohail sends the image. Why it matters: Without the reference, "looks like the screenshot" is unverified; differences would be found late. | Built from brief text only. Sohail to send `sage-3/company.png`; then compare page by page and fix differences. | Open — v6 / Sohail |
| D92 | **Mobile fonts are platform fallbacks; tokens are copied, not a shared package (frontend v6, 2026-12-11):** Playfair Display / Inter / IBM Plex Mono are not bundled in mobile — serif display / system sans / mono figure roles use honest platform fallbacks, no font files added. The v6 token values are copied into mobile (AA pairs pinned by test), not consumed from a shared tokens package, so web and mobile values can drift if one side changes. Why it matters: Bundled fonts and a shared package are the durable fix; copies and fallbacks are a phase-one shortcut that must not be mistaken for parity. | Fallbacks + copied tokens as built. Decide in mobile phase two (D90): bundle the fonts and extract a shared tokens package, or keep copies with the AA test as guard. | Open — v6 / mobile |

## 21. Free providers behind universal adapters 2026-12-12 (D93–D98)

Sohail's ruling 2026-12-12: no budget for paid things; free providers
and methods only; build universal so a paid provider is adopted later
by a new adapter + registration + config + key (not config-only), never a redesign. Spec/plan/tasks in
`specs/free-providers/`. FinBERT (D81) and PSX pilot (D82) remain
parked, decide later; Learn stays in app, out of thesis focus.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D93 | **Free-only providers + universal adapter rule (Sohail, 2026-12-12):** every external provider (prices, macro, LLM, voice) sits behind the existing port interface, selected by `config/providers.yaml` + env keys. No paid service, no card-required tier. Adopting a paid provider later = new adapter class + registration in the module composition root/factory + config block + key (+ cache/UI notes where the provider shape differs; exact steps in each adapters README — not config-only); engines and contracts do not change. Missing key = fail closed / deterministic fallback, never invented data. | Built as ruled; adapters READMEs document paid adoption per area. | Open — Sohail ruling |
| D94 | **Free EOD price adapters implemented, key-blocked (2026-12-12):** Twelve Data Basic and Massive Stocks Basic behind `MarketDataSource`, config-selected (`PRICE_PROVIDER`), unadjusted daily Decimal bars, pacing/timeout/retry, provider + as-of date on figures, personal/internal educational use, no raw-price redistribution. Tiingo stays backup-only and unimplemented (storage ban). | No key yet: price metrics/header stay Not available. Sohail creates one free key (Twelve Data or Massive) to go live; Pakistan signup unverified. | Open — key needed |
| D95 | **Macro adapters Treasury/BLS/BEA, no FRED (2026-12-12):** Treasury yield curve (no key), BLS CPI/core/unemployment (v1 no-key; optional free key) — both fixture-tested only: no captured live payload is kept in the repo, so the earlier live-verified claim is downgraded until re-verified live on Sohail's machine, BEA GDP/PCE (free UserID needed). Fetch-through cache, no DB storage, derived values labelled, per-indicator fail-closed. `GET /api/v1/acquisition/macro`. | Treasury+BLS need no key but are fixture-tested only (re-verify live, D98); BEA indicators unavailable until `BEA_API_KEY`. BEA table ids T10101/T20804 unverified live — verify after signup. | Open — BEA key + verify |
| D96 | **LLM Gemini free primary + Groq free backup (2026-12-12):** structured-JSON statements, verifier unchanged, failover + circuit breaker inside 12s budget, NFR-9 per-attempt log with cost 0 + shadow cost, deterministic fallback when both down or no keys (fake adapter now tests-only). Gemini free-tier content-use disclosed; no personal data sent. | No keys yet: deterministic fallback answers. Sohail creates free Gemini + Groq keys; first live smoke must confirm Gemini responseSchema dialect. | Open — keys needed |
| D97 | **Voice Groq Whisper STT + honest browser TTS (2026-12-12):** language pinned en/ur, editable transcript, backend 5MB cap, missing key = bilingual 503 + typing fallback. TTS requires matched device voice (ur-PK/ur for Urdu, never Hindi/Arabic), sentence chunking, honest no-voice message. Piper/Azure F0 documented as later options, not built. Audio disclosure in UI/docs. | No Groq key yet: backend voice unavailable honestly; browser recognition/TTS where device supports. | Open — key needed |
| D98 | **Live-verification remainder (2026-12-12; claim downgraded in the audit fix batch):** no captured live payload is kept in the repo for any provider, so Treasury and BLS are fixture-tested only, not live-verified as earlier recorded; Twelve Data, Massive, Gemini, Groq, BEA are also fixture-tested only (no keys), and Pakistan signup is unverified for keyed providers. Re-verify live on Sohail's machine: Treasury/BLS need no key, the rest on first key use, before citing any of them in the thesis. | Fixture-tested only, all providers. Verify each live before thesis claims. | Open — verify live |

## 22. Audit fix batch 2026-12-12 (D99–D100)

Recorded during the free-providers audit fix batch (3 BLOCKER /
14 MAJOR / 24 MINOR / 4 NIT addressed; coordinator gate counts are in
STATUS.md / CHANGELOG.md once the gate runs).

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D99 | **Raw close is never displayed or returned (Sohail-approved fix, 2026-12-12):** the free price tiers are personal/internal non-display licences, so the latest-price endpoint returns as-of labelling only (trade date, provider, currency, exchange, adjustment basis, retrieved-at, staleness) and the web/mobile UI shows calculated metrics with source + price-as-of date — never the raw close, even if an older backend payload still carries one (the client parser drops it). Why it matters: displaying or redistributing raw free-tier prices would break the licence the data was fetched under. | Built as ruled (backend schema, client parser, UI labelling). Supervisor confirmation at the end-of-project session. | Open — Sohail-approved, supervisor to confirm |
| D100 | **Ingest endpoint auth still needed (audit fix batch, 2026-12-12):** `POST /api/v1/acquisition/ingest` is unauthenticated because the web UI triggers it without a login. It is per-IP rate limited (config/providers.yaml `price.ingest_rate_limit`) as the only guard for now. Why it matters: anyone who can reach the API can trigger SEC/provider fetches and writes; rate limiting bounds abuse but is not authentication. | Rate-limit-only for now. Decide before any public deployment: require login (and rewire the UI trigger), an API key, or keep public with the limit — team decision (R01). | Open — decision needed |

## 23. Non-expert readability overhaul 2026-12-12 (D101)

Sohail's ruling 2026-12-12: a non-expert must be able to read every
screen. Backend, web and mobile were overhauled the same day (local
commits only, not pushed).

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D101 | **Non-expert readability standard (Sohail, 2026-12-12):** readable numbers everywhere — stored fractions read as percents, multiples as ×, money compact with scale word + approx mark, scores against their scale top, human dates; currency only from the data, never assumed. Every figure carries a plain name, a meaning and how-to-read (figures.* guide, EN+UR exact parity) next to the number. Metric/rule codes (MET-/RULE-) appear only inside the evidence receipt as a labelled reference, never on a reading screen. Exact stored values appear only in the evidence receipt; reading screens show the rounded plain form and say so. The company summary is latest-period plain sentences, not a metric dump. The claim verifier traces the canonical plain forms (e.g. 67.8%, ≈ $19.3 billion, 1.22×, 8 of 9) back to the exact evidence values, and tracing is unit/currency/metric-aware (judge caveat fixed 2026-12-12): evidence carries its metric/unit/currency context, only that figure's own form family and currency trace, and evidence with no unit context traces exact/plain forms only — an invented currency, percent, multiple or score blocks. A plain number is still a verified number and a wrong plain number still blocks. Why it matters: the system is for non-experts; a raw decimal wall or a code is a failed explanation even when the maths is right, and rounding for reading must never weaken verification. | Built as ruled across backend (plain formatter, summary, verifier), web (formatting + guide + screens) and mobile (formatting, guard, screens, localised scale words + recorded-on evidence date). Judge caveats fixed 2026-12-12: context-aware verifier tracing, backend compact-money approx mark, assistant display values with metric_id, web summary mirroring the backend grouped standard with an honest deterministic badge (caveat: the report payload has no period_type, so web picks the latest single period and cannot prove it annual), Urdu scale words aligned to ہزار/ملین/ارب/کھرب everywhere, and mobile figures.plainText.* labels wired at every call site. One remainder: English metric/rule catalogue names inside backend prose on mobile (D90). Confirm the standard at the end-of-project session; any new screen follows it from the start. | Open — Sohail ruling, built |

## 24. Night run T5 filing-event observation 2026-12-13 (D102)

Built on branch `night-run-1` (local only, not pushed) as OBS-001 in
`docs/04-specs/risk-rules.md`; T5 report preserved in the private project archive.

| # | Decision | Fallback / state | Status |
|---|----------|------------------|--------|
| D102 | **OBS-001 filing-event observation needs supervisor approval (night run T5, 2026-12-13):** a documented observation tile (not a ninth SRS risk rule, never in the M4 engine, no score/ranking/advice) showing dated NT 10-K/NT 10-Q late notices and 8-K Item 4.01/4.02 events from SEC submissions feed fields only, with filing links and plain EN/UR "what this means" wording. Open points for the supervisor: approve the observation scope and wording; whether amendments (`NT 10-K/A`, `NT 10-Q/A`, `8-K/A`, currently included via config) count; whether a `lookback_days` window should replace the current null (every feed row returned is checked, range always shown); whether the tile belongs in the SRS/thesis as new scope or stays an evidence display. Why it matters: a new evidence surface must not quietly become an unapproved risk rule or imply a clean bill of health — "none found" always names the checked range and unreadable feeds fail closed. | Built as an observation only, config-listed forms/items, `TODO(supervisor)` in `config/risk_rules.yaml` + risk-rules.md; synthetic-tested only, first live ingest verifies the real feed (D98 pattern); mobile tile remains D90 parity phase two. | Open — supervisor decision (new observation scope) |

## 25. Risk threshold values still needed from supervisor (2026-12-22)

Recorded again explicitly because the code side is now complete and
only the numbers are missing. Every threshold in
`config/risk_rules.yaml` (`threshold_version: "0.1.0-provisional"`)
is still `null` / `TODO(supervisor)`; no threshold has been invented.

| # | Decision | Fallback used meanwhile | Status |
|---|---|---|---|
| D103 | Supervisor to set (or confirm leaving unset) each RULE-001–RULE-005 threshold: `min_current_ratio`, `min_quick_ratio`, `min_net_margin`, `max_debt_to_equity`, `min_interest_coverage`, `min_fcf_margin`, `consecutive_declining_periods`, and to confirm the `threshold_version` bump that must accompany any change. | Null behaviour is explicit in code: a threshold-dependent leg with a null threshold reports not evaluated with its reason, never fires, and never crashes; RULE-002/RULE-004 threshold-free legs still judge (D13). Malformed config (non-finite/non-numeric value, bad version shape, unknown key) is a clear validation error naming rule, key and value. | Open — supervisor decision (threshold values) |
