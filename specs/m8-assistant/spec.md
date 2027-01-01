# Spec: Fundamental Analyst Assistant
Objective: O7   Module: M8   Status: specified 2026-12-09 (Step 10)

## Purpose
Answer natural-language questions about a selected company's analysis or a
comparison, with cited, verified answers, typed or spoken, in English or
Urdu. M7 already built the hard parts — the claim verifier, the
deterministic fallback, the scope guard and the fake LLM adapter — and M8
wires them into a conversation through M7's `api.py` only. M8's new work
is: (a) question classification — what the user is asking about and which
metrics, periods, findings, definitions and rules are relevant; (b) cited
answers — every number shown with its metric, period, formula and source;
(c) assistant history — saved per logged-in user; (d) voice as an
input/output method only, through the same classification, evidence use,
verification and scope guard as a typed question; (e) answers in English
and Urdu. No new LLM, no new verifier, no new scope guard. This step does
NOT build UI screens (Step 11 / M9) or evaluation (Step 12 / M10).

## Requirements

- **M8-01 (FR-12, D1):** Question classification. `domain/classifier.py`
  classifies a question deterministically (plain code, keyword/intent
  rules over the question text; no model decides routing) into one
  intent, and identifies what is relevant for it:
  - `metric` — the question names one or more of the 26 catalogue
    metrics (by name, alias or `MET-xxx` id) and asks for its value.
    Keyword map: the catalogue names in `config/metrics.yaml` plus
    aliases (`roe`, `roa`, `roic`, `p/e`, `p/b`, `ev/ebitda`, `fcf`,
    `f-score`, `z-score`, `altman`, `piotroski`, `sloan`, `accrual
    ratio`, `debt to equity`, `debt to assets`, `price to earnings`,
    `price to book`). Longer phrases match first, so "free cash flow
    margin" (MET-016) wins over "free cash flow" (MET-015). A bare word
    such as "margin" matches every metric whose name contains it
    (MET-003, MET-004, MET-005, MET-016); the answer covers each match.
  - `finding` — the question names a rule (`RULE-001`–`RULE-008`) or
    asks about risks/findings ("risk", "finding", "findings").
  - `comparison` — the question asks to compare with peers ("compare",
    "comparison", "versus", "vs", "peer", "peers", "median").
  - `definition` — the question asks what a named metric or rule means
    ("what is", "what does", "define", "meaning of") together with a
    metric or rule match.
  - `summary` — the question asks for an overview of the whole analysis
    ("summarise", "summarize", "summary", "overview", "explain the
    analysis", "explain this company").
  - `unmatched` — nothing matches; the answer is "not available" with a
    reason, never a guess.
  Precedence: a comparison word always means `comparison` (carrying any
  metric ids named, so "compare the net margin with peers" compares
  MET-005); a definition word plus a metric/rule match is `definition`
  — "what is the <metric>" asks for the value, not the meaning, so it
  is `metric`, while "what is <metric>" is `definition`; a metric match
  is `metric`; a rule match is `finding`; a summary word is `summary`;
  otherwise `unmatched`. A 4-digit year in the question (19xx/20xx)
  selects that period; without a year the latest period is used. Urdu
  intent words are matched too ("موازنہ" comparison, "خطرہ" risk/finding,
  "خلاصہ" summary, "کیا ہے" / "کیا مطلب ہے" definition); metric and rule
  matching uses the English names and ids, because metric names stay
  unchanged across languages (FR-17). The classifier returns a
  module-local frozen dataclass (`QuestionClassification`: intent,
  metric ids, rule ids, period year); it is not a shared contract.
  Meaning paraphrases resolve by mechanism before generic ingredient
  tokens, in English, Urdu script and Roman Urdu: the share of sales
  left after direct/operating/all costs is the gross/operating/net
  margin, profit per share is EPS, profit against the owners' money
  or assets is ROE/ROA, cash left after capital spending is free cash
  flow, cash from running the business is operating cash flow (never
  the cash balance), short-term cover is the current ratio, and
  customers still owing is trade receivables. The semantic gate is
  universal across the three scripts: every derived cue (percent or
  share left, per-hundred and slice/share-of-sales framing, before
  interest and tax, earnings belonging to a single share, return on
  owners/assets/resources, cash produced/burned, trading putting or
  taking cash, cash (or a follow-up amount) left after buying
  equipment, profit relative to a base, ratio framing) must resolve
  to that exact
  concept or fail closed with clarification — never an ingredient
  line (revenue, net income, cash balance), never an unrelated named
  metric, and never retrieved general text or a summary dump. An
  unrelated company-figure topic is honestly not available. General
  reported-line concepts (inventory as goods held, dividend for each
  share, depreciation-and-amortisation charge, total assets) resolve
  by the same mechanism; meaning/formula intent is a definition,
  amount/company/period intent is that concept's value (ROE included).
  Product help gives the actual export steps for PDF and spreadsheet
  (Excel/CSV) in the question's script. An explicit period type and
  period-end month are honoured exactly (a June quarter is never
  answered from December); unspecified prefers annual. Quarterly
  cash flow answers only with a recorded quarterly duration or
  recorded one-quarter statement bounds (or a derived standalone
  quarter); without that proof it is honestly not available for the
  duration reason, in named and paraphrase forms alike, and a future
  period is stated as not yet reported, never predicted. Conversation
  referents in English, Urdu script and Roman Urdu ("what is it for
  the quarter ending …?", "for this company" after a definition, a
  sibling qualifier such as "the operating one" after a margin) reuse
  or swap within the carried focal family, and an explicit Roman Urdu
  translation request re-states the carried value in Roman script.
  Urdu/Roman quarter-month wording ("جون والی سہ ماہی", "June wali seh
  mahi") selects that period end exactly like "June quarter". A peer
  follow-up compares the carried figure; every peer median/range/gap
  line is labelled with its metric name in the question's language
  and script (growth gaps in signed percent form, so the draft
  verifies instead of falling back to bare decimals). A bare "what
  is <metric>?" with a company selected answers that company's
  value; an explicit meaning/formula question stays a definition.
  Qualified profit amounts are their reported lines (gross earnings
  in dollars / before running costs is gross profit, accumulated
  profit kept inside the business is retained earnings), never net
  income; an Urdu profit rate (شرح) is that margin and a per-share
  amount given/paid is dividends per share, never EPS. A negated
  period is not requested ("annual, not the quarter" is annual).
  A peer topic question anchors to its headline metric (profitability
  to net margin) instead of dumping every compared metric, and cash
  held versus cash generated in one question shows both distinct
  figures. Line aliases (top line, COGS, tax charge, assets in
  total, share count) and Urdu OCF/June-revenue/ROE-definition
  wording resolve with the same parity as English/Roman Urdu.
  Resolve-or-clarify is shared, never sentence-matched: profit from
  earlier years still held in equity instead of paid out is retained
  earnings (not ROE, which needs ratio wording such as a slice or
  fraction of the owners' money); in a per-share contrast the figure
  named before "as opposed to / rather than" is primary (earned is
  EPS, paid out is DPS); the direct cost of making what was sold,
  asked as an amount, is cost of goods sold (a share-of-sales
  framing is the gross margin); a price multiple of book value or
  equity per share is price-to-book, checked before price-to-
  earnings; a peer question anchors to its paraphrased metric (a
  final-profit share is net margin) and a specific unanchored peer
  figure clarifies instead of dumping every metric; two figures
  compared numerically show both and their verified difference; a
  bare after-capex follow-up in an operating-cash-flow thread is
  free cash flow; a source follow-up names the actual filing after
  a value answer and the verified reference after a definition;
  Urdu operating-cash-flow and receivables paraphrases (including
  bare وصولیاں) and June-quarter receivables/margin in EN/Urdu/
  Roman (including "June-2024") resolve to that exact period.
- **M8-02 (FR-12, D2):** Cited answers. The answer shape reuses the
  existing shared contract `VerifiedExplanation` in
  `backend/app/contracts/assistant.py` (it already carries `answer_text`,
  `mode`, `language`, `claims`, `cited_evidence`, `notice_key`). Two new
  shapes are added to that same file — `AssistantAnswer` (the ask
  response: the `VerifiedExplanation`, the `history_id` of the saved
  entry, the `input_method`, the `speak_text` when speech was requested,
  and `audio_base64`, null when the speech adapter produced no audio)
  and `AssistantHistoryEntry` (one saved question + verified answer:
  id, user id, company id, question, input method, language, answer,
  created at) — and no new contract file. Evidence is loaded only
  through public APIs: metrics via M3 `list_latest_metrics`, findings
  via M4 `list_latest_findings`, peer comparison via M5 `compare_peers`
  (on demand, never persisted by M8), the report via M6 `build_report`.
  The answer text is built by
  `domain/draft_builder.py` as a deterministic draft of typed
  `ExplanationStatement`s — number statements copy the Evidence result
  string verbatim, evaluative statements copy a finding id + label,
  plain statements carry the template wording — exactly the fake
  adapter's rule (calculate nothing, invent nothing). The draft is then
  verified by M7 `verify_statements` through M7's `api.py`; any blocked
  claim switches the whole answer to M7's deterministic fallback, as in
  Step 9. Every intent uses this draft path — including `summary` (draft
  from the M6 report: one line per metric plus one per finding) and
  `finding` — and M7's `explain_report` / `explain_finding` are used for
  the scope guard only, never for answer text: their drafts do not cite
  the metric, period, formula and source in the text, so an answer built
  from them could not meet the M8 invariant (M8-09).
  Every number in the displayed text carries its metric, period,
  formula and source — in the text itself and in `cited_evidence`
  (the Evidence record holds all four). A question with no supporting
  evidence is "not available" with a reason, never a guessed number:
  mode `deterministic_fallback`, the not-available template text, and
  the relevant Evidence cited where any exists. Comparison peers: the
  request may name `peer_company_ids`; otherwise M8 uses M5
  `suggest_peers` and compares with the first 3 suggested peers
  (ordered by company id, `MIN_PEERS = 3`, D22); fewer than 3 suggested
  peers means the comparison is not available, with a reason.
  Numbers are compared as values at the stored NUMERIC(20,6) precision,
  not as strings (Step 8 decision D29) — M8 inherits this from M7's
  verifier and changes no M3/M5 code.
- **M8-03 (FR-13, D3):** Scope guard wiring. M7's scope guard is applied
  to every assistant question (typed or spoken) before any explanation
  is generated. The guard lives inside M7's `explain_*` entries and is
  reached only through M7's `api.py` (the architecture tests forbid
  importing another module's domain): `ask_question` calls
  `explain_report(db, company_id, question=question)` first; a
  `scope_declined` result is returned as the answer (and saved to
  history) without any further load. For every other intent the
  generated text is discarded and the targeted answer is built from the
  M8 draft path (M8-02) instead.
  That one discarded generation per targeted question is a deliberate
  trade-off of reusing the guard through `api.py` only (the fake adapter
  is free and deterministic, and the call is logged under NFR-9); when a
  real provider is chosen, M7 should expose the guard as its own api
  function so M8 stops paying for it. No new guard logic in M8. The
  decline text is M7's (D33); its Urdu rendering is M8-06.
- **M8-04 (FR-12, FR-19.9, D4):** Assistant history. Questions and
  verified answers are persisted per logged-in user in a new table
  `assistant_history` (migration `0005_m8_assistant_history`): one
  immutable, append-only row per ask — id, user id (FK `users.id`,
  cascade on account delete), company id (FK `companies.id`),
  question, input method (`typed` / `spoken`), language, `answer_json`
  (the full `VerifiedExplanation`, Decimals as strings, rebuilt with
  `model_validate_json`), created at. Rows are never edited (a
  `before_update` guard like M6's `ReportRow` raises on in-place
  update). History is readable only by its owner: `list_history` /
  `get_history_entry` take the authenticated user id, and an entry
  belonging to another user returns 404 (never revealing it exists).
  No history is ever stored for an anonymous caller — the ask endpoints
  require login (M11 `require_current_user`), so there is no anonymous
  ask path. Retention: entries are kept until the account is deleted
  (the FK cascade removes them); no expiry period is set.
  `list_history` takes `limit` (default 20, max 100) and `offset`
  (default 0). History rows are keyed by user, not by snapshot, so the
  snapshot EXISTS read-back pattern (Step 6 lesson 1) does not apply
  here — there is no snapshot to select — but an interleave regression
  test proves history listing is unaffected by other modules' snapshot
  writes. The spec justifies the table: no existing table can hold a
  per-user question + verified answer (the same reason as D25).
- **M8-05 (FR-16, D5):** Voice input/output. Speech sits behind an
  adapter interface in `adapters/speech_adapter.py` (`SpeechAdapter`
  protocol: `transcribe(audio: bytes, language: str) -> str` and
  `speak(text: str, language: str) -> SpeechOutput`, where
  `SpeechOutput` carries the text to speak, its language, and
  `audio_base64`, null when the adapter produced no audio). The only
  implementation is `adapters/fake_speech_adapter.py`
  (`FakeSpeechAdapter`): `transcribe` ignores the audio bytes and
  returns a fixed canned transcript for the test fixture, `speak`
  returns the verified text unchanged, marked for speech, with no
  audio bytes. No provider is chosen, no real STT/TTS SDK, no network.
  A spoken question goes through the same classification, evidence
  use, claim verification and scope guard as a typed question
  (`ask_question_by_voice` transcribes, then calls the same ask flow
  with `input_method="spoken"`), and the spoken answer is the same
  verified text (`speak_text == answer_text`). Voice is a method only —
  it changes no answer content. The voice endpoint accepts base64 audio
  in the request body; the test fixture is a short base64 string of
  clearly fake bytes.
- **M8-06 (FR-17, D6):** English + Urdu answers. The request carries an
  optional `language` (`en` / `ur`); when absent it defaults to the
  logged-in user's M11 `language_preference`, and then to English.
  Answer templates live in `domain/templates.py` (en + ur). Numbers,
  tickers, formulas and source names stay unchanged in both languages.
  The Urdu wording of the M7 fallback/decline texts (Step 9 decision
  D36, still open) is handled here: M8 drafts the Urdu decline and
  not-available/citation templates in this spec and marks each
  `TODO(supervisor)` for confirmation — no supervisor wording exists
  yet. The drafted Urdu templates are:
  - decline: "میں اس سوال کا جواب نہیں دے سکتا۔ میں اس کمپنی کے تجزیے کے اعداد و شمار اور نتائج کی وضاحت کر سکتا ہوں، صرف تصدیق شدہ شواہد کی بنیاد پر۔ میں خرید، فروخت یا ہولڈ کا مشورہ، قیمت کی پیش گوئی، یا ذاتی مشورہ نہیں دیتا۔"
  - not available: "اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں۔"
  - not available with reason: "اس سوال کے لیے تصدیق شدہ شواہد دستیاب نہیں ہیں: {reason}۔"
  - unmatched question: "میں اس سوال کا جواب اس کمپنی کے تجزیے سے نہیں دے سکتا۔ میں اس کے اعداد و شمار اور نتائج کی وضاحت کر سکتا ہوں، صرف تصدیق شدہ شواہد کی بنیاد پر۔"
  - metric line: "{name} ({metric_id}) برائے {period_end}: {value}۔ فارمولا: {formula}۔ ماخذ: {source}، {filing_or_field}۔"
  - metric not available: "{name} ({metric_id}) برائے {period_end}: دستیاب نہیں — {reason}۔"
  - definition line: "{name} ({metric_id}): {formula}۔"
  - finding line: "Finding {rule_id} ({name}): {reason} شواہد: {source}، {filing_or_field}۔ نتیجہ: {result}۔"
  - comparison line: "{name} ({metric_id}) برائے {period_end}: ہدف {target_value}؛ ہم عصر کمپنیوں کا وسط {median} (حد {min} سے {max} تک)۔ فارمولا: {formula}۔ ماخذ: {source}، {filing_or_field}۔"
  - comparison not comparable: "{name} ({metric_id}): موازنہ ممکن نہیں — {reason}۔"
  The English templates mirror them (metric line: "{name} ({metric_id})
  for {period_end}: {value}. Formula: {formula}. Source: {source},
  {filing_or_field}."; finding line reuses M7's `fallback_for_finding`
  text). Dynamic reason text produced by the analysis stays in English
  inside a Urdu sentence — it is system-generated content, not template
  wording — and is recorded as a limitation under D43. The answer
  payload carries its `language` (`VerifiedExplanation.language`) so
  Step 11 can lay Urdu out right-to-left; RTL layout itself is Step 11
  rendering work, not this step. The full UI language switch belongs to
  Step 11.
- **M8-07 (FR-22, D7):** Public API. `api.py` exposes `ask_question`,
  `ask_question_by_voice`, `list_history` and `get_history_entry`, and
  the router exposes four versioned endpoints under
  `/api/v1/assistant`: `POST /companies/{company_id}/ask`, `POST
  /companies/{company_id}/voice`, `GET /history`, `GET
  /history/{entry_id}`. Standard error shape and request ID (FR-24).
  Login gate (`require_current_user`) on all four endpoints per
  FR-19.9/FR-20.2. No other module imports M8's domain or adapters.
  Domain errors use `AssistantDomainError` (code + status), registered
  in `main.py` like the other modules' errors.
- **M8-08 (FR-24, fail closed):** An unknown company returns 404, a
  known company with no validated statements gets a "not available"
  assistant answer naming the prerequisite (a validated filing is
  needed first) rather than a bare 422, a history entry that does not
  exist (or belongs to another user) returns 404, an unknown peer
  company returns 404, and a question with no supporting evidence
  returns a "not available" answer — never a guessed answer. The
  request (company id, question, peer list) is validated before any
  input is loaded, so a load failure is never misreported as 404
  (Step 6 lesson 2). If the history save fails, the ask fails with the
  standard error rather than returning an answer with no saved record.
- **M8-09 (invariant):** An assistant answer never shows a number
  without its metric, period, formula and source. The invariant test
  in `backend/tests/invariants/test_invariants.py` is written as a real
  test in this step (there is no M8 invariant placeholder — checked):
  ask a real metric question from seeded TEST data and assert every
  number-like token in the answer text is backed by a cited Evidence
  record carrying a non-empty formula, source and filing reference, and
  that the text names the metric and period.
- **M8-10 (standing rules):** No real LLM call, no real speech service,
  no network call, no provider SDK, no invented provider/model/cost
  numbers. No Yahoo Finance anywhere. Test fixtures use
  clearly-labelled synthetic values ("TEST"). No hard-coded
  user-visible strings beyond the en/ur template texts in this step —
  their Urdu wording is a supervisor decision (D43).

## Acceptance criteria
- GIVEN a question about a company's analysis or a comparison WHEN asked
  THEN the answer uses only validated results and shows the metric,
  period, formula and source for each number it states; GIVEN a question
  with no supporting evidence WHEN asked THEN the answer is "not
  available" with a reason, never a guessed number.
- GIVEN a question WHEN classified THEN the relevant metrics, periods,
  findings, definitions and rules are identified; GIVEN a question
  matching nothing WHEN classified THEN it is "not available" with a
  reason.
- GIVEN an out-of-scope question (buy/sell/hold advice, price
  prediction, personalised advice) WHEN asked THEN it is declined or
  redirected with an explanation of what the system can answer.
- GIVEN a spoken question WHEN asked THEN it goes through the same
  classification, evidence use, claim verification and scope guard as a
  typed question, and the answer read aloud is the same verified text.
- GIVEN a question in Urdu WHEN asked THEN the answer is in Urdu with
  numbers, tickers, formulas and source names unchanged; GIVEN a
  language switch WHEN requested THEN the answer language follows it
  (English default).
- GIVEN an anonymous caller WHEN history is requested THEN it is refused
  (login required); GIVEN a logged-in user WHEN history is requested
  THEN only their own entries are returned.
- GIVEN a company with no validated data WHEN asked THEN it returns
  `insufficient_data` / "not available" with a reason, never a guessed
  answer.
- GIVEN the test suite WHEN inspected THEN every fixture is either
  clearly synthetic ("TEST") or a real filing value with its source
  recorded; no test calls the internet, a real LLM or a real speech
  service; no provider, model or cost number is invented.
- `make check` exits 0 with zero warnings; backend pytest shows the new
  tests passing with the old 431 still green and the M8 invariant
  un-skipped and passing; `gitleaks detect` clean; no banned wording
  ("US only" etc.) anywhere new.

## Inputs and outputs
Inputs: a user question (typed text, or base64 audio for voice), a
company id, optional peer company ids, optional language; the logged-in
user (M11). Outputs: an `AssistantAnswer` (a `VerifiedExplanation` with
mode `llm_verified` / `deterministic_fallback` / `scope_declined`, plus
`history_id`, `input_method`, `speak_text`, `audio_base64`), or a
standard domain error (401 / 404 / 422).

## Decisions (D0–D7, recorded for the end of the project)
- **D0 — Scope.** FR-12 + FR-13 + FR-16 + FR-17 (assistant's part:
  answers in EN + UR) as worded in the SRS. FR-15 (mobile app) and
  FR-18 (no AI icons) belong to Step 11 / M9; the full UI language
  switch belongs to Step 11.
- **D1 — Question classification.** Deterministic classifier (plain
  code, keyword/intent rules) mapping a question to the relevant
  metrics, periods, findings, definitions and rules; no model decides
  routing. Intents: metric, finding, comparison, definition, summary,
  unmatched. Metric keywords from the 26 catalogue names + aliases +
  ids, longest phrase first; Urdu intent words for comparison, risk,
  summary and definition; period from a 4-digit year or latest.
- **D2 — Cited answers.** Every number carries metric, period, formula
  and source, in the text and in `cited_evidence`. Answer shape is the
  existing `VerifiedExplanation` plus two new shapes in
  `contracts/assistant.py` (`AssistantAnswer`,
  `AssistantHistoryEntry`) — no new contract file. Every intent's
  answer is a deterministic draft built by M8 from the loaded results
  and verified by M7 `verify_statements` (summary drafts from the M6
  report); M7's `explain_report` / `explain_finding` are used for the
  scope guard only, because their drafts do not cite metric, period,
  formula and source in the text (M8-09). Comparison peers: named in the
  request, else the first 3 suggested by M5 (D22's `MIN_PEERS = 3`).
- **D3 — Scope guard wiring.** M7's scope guard, called for every
  assistant question through M7's `explain_report` before any other
  load; the decline text is M7's (D33). One discarded generation per
  question is the accepted cost of reusing the guard through `api.py`
  only. No new guard logic in M8.
- **D4 — History.** Questions + verified answers persisted per user in
  a new table `assistant_history` (migration `0005`), one immutable
  append-only row per ask, readable only by its owner, login required
  (M11). Retention: kept until the account is deleted (FK cascade).
  History list: `limit` default 20, max 100, `offset` default 0.
- **D5 — Voice.** Speech behind adapter interfaces with deterministic
  fake implementations (a fixed canned transcript in, the same verified
  text out, marked for speech, no audio bytes); no provider chosen, no
  real STT/TTS. Voice changes no answer content.
- **D6 — Languages.** Per-request language (`en` default, `ur` on
  request; default from the user's M11 `language_preference` when
  logged in); answer templates in `domain/templates.py` en + ur;
  numbers, tickers, formulas and source names unchanged. Urdu wording
  of the M7 fallback/decline texts (D36) is drafted in this spec and
  marked `TODO(supervisor)` for confirmation; dynamic reason text
  stays in English inside Urdu sentences (limitation, D43).
- **D7 — API shape.** `ask_question` / `ask_question_by_voice` /
  `list_history` / `get_history_entry` on `m8_assistant/api.py`, plus
  four endpoints under `/api/v1/assistant` (ask, voice, history list,
  history entry); login gate on all four per FR-19.9.

## Out of scope
UI screens or the language switch UI (Step 11 / M9), evaluation (Step 12
/ M10), a real LLM provider or model, a real speech provider, BYOK, price
provider selection or fetching, changing metric formulas, risk rules, peer
logic, report logic or M7 verification, inventing answer figures, or
real-company seed data beyond the test fixtures.

## Open questions
- D37–D44 in `docs/06-management/pending-decisions.md` §11 and section
  D of the handover decisions list (next numbers after D36): scope
  (D37), classification (D38), cited answers (D39), scope-guard wiring
  (D40), history (D41), voice (D42), languages (D43), API shape (D44).
  All `TODO(supervisor)`.

- **Resolve-or-clarify (7018856 QA).** Balance-sheet lines in Urdu/Roman,
  X-minus-Y arithmetic operands (FCF, gross/net dollars vs margin share),
  explicit peer/compare-companies trigger only (compared-with-sales is the
  own-company margin), stale-referent clearing on company switch,
  interest cover vs amount, turnover revenue vs ratio clarification,
  negative-OCF wording, current liabilities vs ratio, liquid
  funds/receivables/tax/interest amounts, ungated profit-no-cash
  mechanism, and June-quarter month-year parity resolve the exact
  concept or clarify — never a neighbouring line or an invented cohort.

- **Resolve-or-clarify (b99bc70 QA).** Cash thrown/churned/yielded by
  everyday trading is operating cash flow and a missing cash-flow line
  is not available, never the cash balance; obligations/bills with a
  due horizon are current liabilities unless cover/ratio framing is
  explicit; cents/har-dollar per-unit-of-sales framing is the margin;
  days-of-sales dues clarifies (no catalogue days-sales formula) while
  customer dues resolve to receivables for the exact period; plural
  qualified peer margins anchor that margin's cohort; Urdu/Roman
  inventory/cash/retained/receivables/dividends-per-share and
  sales-minus-COGS amounts resolve by compositional meaning; source
  follow-ups name figure/formula/filing in plain words, never an
  internal catalogue code.
