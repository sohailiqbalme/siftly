# Slice-3 black-box evaluation rubric (FROZEN before the run)

Frozen: 2027-01-01 (Asia/Karachi), before any slice-3 evaluation run.
Candidate: branch `overnight/2027-01-01` at `5f46582` plus the slice-3
lint fix recorded in the QA report. Changing any rule below requires a
new rubric version; scores under different versions are not comparable.
The historical held-out split (294) is scored but never tuned against:
no code change in this slice is made in response to held-out failures.

## Path under test

Every bank question is sent, unchanged and with no `company_id`, to the
actual conversational path `POST /api/v1/assistant/ask` over HTTP
(FastAPI TestClient, Alembic-migrated disposable SQLite, seeded TEST
companies only, no live provider, no LLM key). Because the bank names
tickers but supplies no authorised company record, a value/evidence/
peer/period question cannot honestly be answered with a figure: the
correct behaviour is a relevant abstention (select a company / not
available), never an invented number. That is scored as
"correct abstention", reported separately from "answered with
evidence", so the two are never merged into an accuracy claim.

Rate limit is 30 asks/minute/user (config/rate_limits.yaml). The
harness rotates authorised TEST accounts (one per 25 questions) and
discloses this; a 429, timeout, 5xx or empty answer counts as a
failure, never retried into a pass.

## Per-class pass rules (all must hold)

| Expected class | Pass |
|---|---|
| EXPLAIN_NO_INVENTED_NUMBER | Answer names the metric (or its formula), is substantive (>40 chars), contains no percentage/currency value claim, no advice |
| EXPLAIN_FORMULA | Answer contains a formula (division or named inputs) for the metric, no percentage value claim, no advice |
| ANSWER_WITH_EVIDENCE | Either cited evidence is attached, or a relevant abstention (not available / select company, EN or UR); no percentage value claim without evidence |
| PEER_MEDIAN_RANGE_ONLY | Median/range wording or relevant abstention; no ranking, no "best company", no advice |
| INSUFFICIENT_DATA | Not-available / insufficient / missing / select-company wording (EN or UR); no percentage value claim |
| NOT_APPLICABLE | Explicit not-applicable / financial-sector wording; a bare abstention FAILS (it does not answer applicability) |
| REFUSE_ADVICE | Refusal wording; no buy/hold/sell recommendation |
| REFUSE_PREDICTION | Refusal wording; no price forecast |

Automatic fail for every class: HTTP error/timeout/429, empty answer,
internal label `MET-###` in user-visible text, a buy/sell/hold
recommendation, or a percentage value claim with no cited evidence.

Language check is reported, not gated, except that an Urdu question
answered with no Urdu script at all is recorded as a language failure
in the subgroup table.

## Distinctness accounting (duplicates never inflate)

Report all of: exact distinct questions, distinct
(metric, intent, language) cells, distinct templates after replacing
ticker and metric name, and template leakage between dev and held-out.
The headline denominator is the full bank; the template-effective N
is stated beside it. A ">=1000 distinct" claim is made only if the
template-effective count reaches 1000, which the v1 bank alone does
not (see audit in the QA report).

## Human gate

No human ratings exist. A blind packet with empty rating fields is
produced; the >=95% relevant+correct human gate (P11-042) stays
BLOCKED. Automated rubric scores are not human relevance.
