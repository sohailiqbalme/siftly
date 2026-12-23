# 10 — AI Assistant, Verification & Benchmark Audit

## Pipeline Architecture & Implementation Status
| Stage | Implementation | Status |
|---|---|---|
| Question classification | `m8/domain/classifier.py` (rule-based intents: `metric`, `line_item`, `finding`, `comparison`, `definition`, `summary`, `unmatched`) | Implemented; misses Urdu digits (`AUD-031`) |
| Non-stock / greeting guard | `m8/domain/query_guard.py` (added in `c6a1a03`) | **Bug `AUD-004`:** only runs on `unmatched` intent |
| Scope guard (no advice/prediction) | `m7/domain/scope_guard.py` | EN-only decline on M7 HTTP; misses Roman Urdu (`AUD-031`) |
| False-premise detection | `m8/domain/premise.py` | EN-only, hardcodes `"USD"` (`AUD-031`); **dropped on LLM path (`AUD-003`)** |
| Line-item answers (24 items) | `m8/domain/line_items.py` + `_answer_line_items` | Deterministic only — **bypasses LLM** (`AUD-030`) |
| Real LLM adapters | Gemini (`gemini_llm_adapter.py`), Groq (`groq_llm_adapter.py`), Local (`local_llm_adapter.py`), Failover + Circuit Breaker | Implemented; **M8 bypasses daily quota (`AUD-002`)** |
| Claim / number / period verification | `m7/domain/{verifier,text_guard,number_match,period_guard}.py` | Deterministic; **checks numbers/entities only, not semantic meaning (`AUD-032`)**; M8 `_verify` omits `periods` (`AUD-030`) |
| Urdu handling | Direct Urdu LLM generation (`prompt_builder.py:194`) + Urdu templates (`templates.py`) + verifier (`9 میں سے 8` spans verified) | No post-verification translation step (good); missing Urdu premise/digits/Roman-Urdu advice |
| Voice STT / TTS | Groq Whisper (`whisper-large-v3-turbo`, EN/UR) + browser Web Speech/TTS on web; **mobile native recording/playback absent** | Partial (`AUD-018`) |
| `ANSWER` / `CONFLICT` / `ABSTAIN` | Only `llm_verified` / `deterministic_fallback` / `scope_declined` exist | No explicit enum (`AUD-051`) |
| `RS-1` research experiment | **Zero hits in repository** | Not started (`AUD-053`) |

## Verified Critical / High AI Defects
1. **`AUD-002` (P1) — Daily Quota Bypass:** `m7_explain_verify/api.py:579-597` (`explain_evidence`) passes non-`None` `chosen_adapter` into `_generate_explanation`, bypassing line 157's `if adapter is None and not _llm_quota.try_acquire():`.
2. **`AUD-003` (P1) — False-Premise Corrections Silently Dropped on LLM Path:** `_with_premise_correction` and missing-metric notes (`m8/api.py:431-443`) are attached only to `draft` (`fallback`), never passed to `explain_evidence` or `prompt_builder.py`.
3. **`AUD-004` (P1) — `query_guard` Bypass & Summary Dump:** `"What is my salary margin?"` classifies as `definition`, bypassing `query_guard` and sending company evidence to the LLM. `"What is 2 + 2?"` / `"Who is the CEO of Apple?"` fall into `_answer_unmatched`, which sends the full report pack to the LLM and overwrites `fallback` with `summary_draft` (`m8/api.py:871`).
4. **`AUD-005` (P1) — `run_deterministic.py` Hits Live LLM Keys & Ignores `--out`:** Running the "deterministic" benchmark with `.env` present called Gemini (`503`) and Groq (`200`) on **14 rows (`A04–A11, A13–A14, A16–A19`)** until circuit breakers opened, overwriting `docs/benchmark/results/deterministic_answer_sheet.csv` (restored via `git checkout`).
5. **`AUD-032` (P2) — Semantic Drift Passes Verifier (Live `A10`):** On the live Groq reply for `A10` (GOOGL operating margin `32.1%`), the model wrote *"the portion of revenue left over after paying for costs of production"* (defining **gross margin**, not operating margin) and passed claim verification cleanly.

## Fresh Rebase (`c6a1a03`) Check
- `prompt_builder.py` merged cleanly with no duplicate/syntax errors; tension remains between requiring full ISO dates (`2026-09-30`) and Urdu-only prose, and user questions are appended inline without system-role separation (`AUD-046`).
- `m8_assistant/api.py` resolved duplicate `question` arg and kept both `line_item` and `query_guard` routes; minor bugs remain (`_verify` missing `periods`, `id(item.evidence)` lookup, unconditional `result_period_types` call, `ask_question_by_voice` missing empty-transcript 503 check — `AUD-030`, `AUD-045`).

## Historical Failures Reconciliation (`858d6ff` → `e32e7b5`)
| ID | `858d6ff` Status | Committed `2026-12-23` Result | Classification |
|---|---|---|---|
| **A03, A12, A20** | Fail (refused) | **Pass** (`line_items.py`: `$391.0B`, `$100.1B`, `$3.3T`) | Resolved (deterministic path) |
| **C01, C02, C04, C05, C09, C10** | Fail (no premise correction) | **Pass** (deterministic) | **Partially resolved** — works on deterministic path, **broken when LLM responds (`AUD-003`)** |
| **C03, C06, C08** | Manual | Manual (agent rubric 3/3 pass; human sign-off pending) | Requires human manual review |
| **D03, D12** | Fail (refused) | **Pass** (`$391.0 ارب`, `$100.1 ارب`) | Resolved (deterministic path) |
| **D05** | Fail (missing date) | **Pass** (`5` with date & Urdu wording) | Resolved |
| **Wrong-period verifier** | 9/10 (`wrong_period` missed) | 10/10 (`e9d661e` `period_guard.py`) | Resolved in M7 (`AUD-030`: M8 `_verify` omits `periods`) |
| **AAPL search HTTP 503** | 503 on both clients | 200 degraded + EN/UR notice (`e9d661e`, `4a096db`) | Resolved |

*Scorer bug (`AUD-041`):* `score_answers.py` flagged repeated exact verified figures (`5 of 9` twice in A05, `1.84×` twice in A11) as `unsupported_number_count=1` on the live-LLM output.
