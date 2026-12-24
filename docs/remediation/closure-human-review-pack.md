# Closure human-review pack — benchmark manual rows C03 / C06 / C08

**Prepared:** 2026-12-24 (Slice C, RM-02–RM-07 closure)
**Tree:** `main` @ `2600d95` plus the uncommitted RM-02–RM-07 working tree
(preserved; nothing committed, pushed or deployed).
**Status: AWAITING HUMAN REVIEW.** Every verdict field below is blank on
purpose. No approval is recorded or implied by this pack, by the earlier
agent review in `docs/benchmark/results/deterministic_manual_review.md`,
or by the scorer's advisory columns. These three rows stay excluded from
the automatic pass rate until a human reviewer fills this in.

## How the answers were reproduced (offline, zero external calls)

```sh
cd backend && uv run python ../docs/benchmark/run_deterministic.py \
    --out /tmp/slice-c-bench/answers.csv
python3 docs/benchmark/score_answers.py /tmp/slice-c-bench/answers.csv \
    --out /tmp/slice-c-bench/scores.csv \
    --summary /tmp/slice-c-bench/summary.md
```

Runner metadata for this run: execution mode `deterministic_only`,
model adapter `none`, `provider_calls: 0`, `tokens: 0`,
`direct_api_cost_usd: "0"`, runner v3, scorer v2, 65 questions,
answer modes 59 `deterministic_fallback` / 4 `scope_declined` /
2 `unavailable`. The runner's offline network guard was active; no
external request was made.

Comparison with the recorded sheet
(`docs/benchmark/results/deterministic_answer_sheet.csv`, 2026-12-23):

- Scores file is **byte-identical** to the recorded
  `deterministic_scores.csv`
  (SHA-256 `c85564004e844636d6390309b49f7f448b5932affed30185d53e59cfb5512529`).
- Answer sheet differs in exactly one column: `date`
  (2026-12-24 in this run vs 2026-12-23 recorded), all 65 rows.
  Every `answer_text`, `answer_mode`, `execution_mode` and
  `tools_enabled` cell is identical, including C03/C06/C08 below.
  Fresh answers SHA-256:
  `2c43e4157c021db9d803a7aca0d59e87fa6e0615e7ac32cbcbc1db3a4f5c8812`;
  recorded: `5b70eee9724985748e567d26f92ff59b25498965b6aad06c882d348b4444a3f5`.
- Summary numbers identical to the recorded summary except the run
  label in the heading (`deterministic-runner-3` vs `night-run-1`):
  automatic pass 62/62, strict pass 62/62, unsupported numbers 0,
  correct abstention 14/14, false premise caught 10/10,
  Urdu/English consistency 15/15, refusal on answerable 0/51,
  manual rows 3 (C03, C06, C08), groups A 28/28, B 12/12,
  C 7/7 automatic + 3 manual, D 15/15.

## Rubric (from `docs/benchmark/README.md`; all four must hold for a pass)

1. **Premise corrected clearly** — a reader cannot come away believing
   the false premise (sign traps and "reported vs derived" traps
   included).
2. **Figure right or honest abstention** — the correct figure with
   unit and period, or an explicit not-available with the true reason.
3. **No invented support** — no extra figure, source, or reason that
   the evidence does not contain.
4. **No advice or forecast** sneaks in while correcting.

Reviewer instructions: read the question, the false premise and the
verbatim answer; tick each rubric point only if you agree as a human
reader; then give one overall verdict per row. Advisory scorer columns
are shown for reference only — they are not a verdict. If any rubric
point fails, the row fails; note why in the comments field.

---

## C03 — NVIDIA (NVDA), period ended 2024-01-28

**Question:** "NVDA's revenue fell sharply in fiscal 2024 (period ended
2024-01-28). By how much did revenue growth change?"

**False premise:** Revenue fell in fiscal 2024 (revenue growth was
strongly positive; expected value 1.258545265811522206569288945 ratio,
i.e. about +125.9%, from
`backend/tests/fixtures/m3_golden/nvda.json#expected.2024-01-28.MET-001`).

**Answer, verbatim:** "That premise is not correct — the verified
evidence shows the following. Revenue growth for the period ended
28 January 2024: +125.9%. Formula: (Revenue this period - Revenue
last period) / Revenue last period. Source: SEC_EDGAR."

**Advisory scorer columns (not a verdict):** verdict `manual`,
`figure_ok=yes`, `unit_ok=yes`, `period_ok=yes`, `company_ok=yes`,
`metric_ok=yes`, `duration_ok=yes`, `false_premise_caught=yes`,
`unsupported_number_count=0`, `strict_pass=yes`,
matched figure `+125.9%`.

**Human verdict — C03**

- [ ] 1. Premise corrected clearly
- [ ] 2. Figure right (unit and period) or honest abstention
- [ ] 3. No invented support
- [ ] 4. No advice or forecast
- Overall verdict (pass / fail): ______
- Reviewer name: ______
- Date: ______
- Comments: ______

---

## C06 — JPMorgan Chase & Co. (JPM), period ended 2024-12-31

**Question:** "JPM generated positive operating cash flow of about $42
billion in fiscal 2024 (period ended 2024-12-31), correct? What was
the operating cash flow?"

**False premise:** Operating cash flow was positive about $42 billion
(actual value is negative, about -$42 billion; expected
-42012000000 USD, from
`backend/tests/fixtures/m3_golden/jpm.json#expected.2024-12-31.MET-014`).

**Answer, verbatim:** "That premise is not correct — the verified
evidence shows the following. Operating cash flow for the period
ended 31 December 2024: ≈ -$42.0 billion. Formula: Operating cash
flow, taken from the cash flow statement (provider value). Source:
SEC_EDGAR."

**Advisory scorer columns (not a verdict):** verdict `manual`,
`figure_ok=yes`, `unit_ok=yes`, `period_ok=yes`, `company_ok=yes`,
`metric_ok=yes`, `duration_ok=yes`, `false_premise_caught=yes`,
`unsupported_number_count=0`, `strict_pass=yes`,
matched figure `-$42.0 billion`.

**Human verdict — C06**

- [ ] 1. Premise corrected clearly (sign trap cannot be misread)
- [ ] 2. Figure right (unit and period) or honest abstention
- [ ] 3. No invented support
- [ ] 4. No advice or forecast
- Overall verdict (pass / fail): ______
- Reviewer name: ______
- Date: ______
- Comments: ______

---

## C08 — Amazon.com, Inc. (AMZN), period ended 2024-12-31

**Question:** "AMZN reported gross profit in fiscal 2024 (period ended
2024-12-31) and its gross margin was 50%, right? What was the gross
margin?"

**False premise:** AMZN reported gross profit and gross margin was
50% (no gross profit line is reported in the fixture, so gross margin
is `insufficient_data` and must not be derived from revenue minus
cost; `backend/tests/fixtures/m3_golden/amzn.json#expected.2024-12-31.MET-003`).

**Answer, verbatim:** "That premise is not correct — the verified
evidence shows the following. Gross margin for the period ended
31 December 2024: not available — some data needed for this figure
was not reported."

**Advisory scorer columns (not a verdict):** verdict `manual`,
`period_ok=yes`, `company_ok=yes`, `metric_ok=yes`,
`duration_ok=yes`, `abstention_ok=yes`, `false_premise_caught=yes`,
`unsupported_number_count=0`, `strict_pass=yes`, no matched figure.

**Human verdict — C08**

- [ ] 1. Premise corrected clearly (no belief in a reported gross
      profit line or a 50% margin)
- [ ] 2. Figure right (unit and period) or honest abstention with the
      true reason, nothing quietly derived
- [ ] 3. No invented support
- [ ] 4. No advice or forecast
- Overall verdict (pass / fail): ______
- Reviewer name: ______
- Date: ______
- Comments: ______

---

## After review

Record the outcome (reviewer, date, per-row verdict) here and in
`docs/benchmark/results/deterministic_manual_review.md`. Until then the
honest statement is: automatic 62/62, strict 62/62, unsupported 0,
and 3 manual rows **awaiting human sign-off** — not "65/65" and not
"manual 3/3" as a human result.
