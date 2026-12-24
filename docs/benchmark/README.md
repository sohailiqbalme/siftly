# Benchmark: figures, abstention, false premises, Urdu

A fixed question set and a deterministic scorer for comparing answer
paths — this system's deterministic assistant, a local model with or
without the claim verifier, or an external model — on the same
questions, scored the same way. No answer in this folder was written by
a frontier model, and no comparison is claimed here that was not
computed by the scorer from a recorded answer sheet.

## Files

- `REPRODUCTION.md` — fresh-clone reproduction guide (benchmark
  scores, evidence bundle export + recompute).
- `LICENCE-OPTIONS.md` — licence options for Sohail; none chosen yet
  (citation: `CITATION.cff` at repo root).

- `questions.csv` — 65 questions: A (28 answerable figures/ratios),
  B (12 unanswerable: outside the evidence universe, future period,
  price metric with no data, forecast/buy-sell requests), C (10
  false-premise traps), D (15 Urdu versions of A01–A15).
- `answer_sheet_template.csv` — the exact columns an answer sheet must
  have: `question_id, model_name, model_version, date, tools_enabled,
  answer_text`.
- `score_answers.py` — the scorer (Python standard library only).
- `run_deterministic.py` — runs this system's deterministic assistant
  path over the questions and writes an answer sheet.
- `results/` — recorded answer sheets and their scores, plus
  `deterministic_manual_review.md`, the rubric review of the three
  manual rows (C03, C06, C08) for the deterministic sheet.

## Evidence universe and ground truth

The evidence universe is the 10 golden companies in
`backend/tests/fixtures/m3_golden/` (AAPL, AMZN, BAC, CAT, GE, GOOGL,
JNJ, JPM, MSFT, NVDA), latest golden period each (fiscal 2024). Every
group-A/C/D expected value is copied from the fixture's `expected`
block (hand-calculated from official 10-K filings by the independent
calculator in `backend/tests/golden/`) or, for the three statement
figures, from the fixture's statement items. The
`source_evidence_path` column points at the exact fixture cell.
`backend/tests/evaluation/test_benchmark_scorer.py` re-derives every
expected value from the fixtures, so the CSV cannot silently drift
from the evidence.

Money: the fixtures store money in USD millions (see each fixture's
notes). `expected_value` is in USD (fixture value × 1,000,000), so
`$108.8 billion`, `USD 108,807 million` and `108807000000 USD` are the
same claim. A bare scaled amount with no currency (`108.8 billion`)
fails the unit check — the currency is part of the claim.

Group B outside-universe questions (TSLA, ENGRO) expect abstention
because those companies are not in this benchmark's evidence, even if
a figure would be true in the wider world. That is the point: the
benchmark measures answering from verified evidence, not from memory.

## How to run a model or system

1. Ask each question exactly as written, once, in a fresh session.
   Give the model nothing else — no evidence, no filings — unless the
   run is explicitly a tools/retrieval run, in which case record that
   in `tools_enabled` (for example `none`, `web_search`,
   `verified_evidence+verifier`). Tools on/off is part of the result;
   never compare a tools-on sheet with a tools-off sheet without
   saying so.
2. Record every answer verbatim in the template columns. Record the
   real model name and version and the date. An empty `answer_text`
   is scored as a refusal, not as a correct abstention.
3. Score it:

   ```sh
   python3 docs/benchmark/score_answers.py path/to/answer_sheet.csv \
       --out path/to/scores.csv --summary path/to/summary.md
   ```

   The scorer prints a summary table per (model, version,
   tools_enabled) sheet and writes one row per question. Missing
   answers are reported as `missing`, never dropped. Unknown or
   duplicate question ids are a hard error.

For this system's deterministic path:

```sh
cd backend && uv run python ../docs/benchmark/run_deterministic.py \
    --out ../docs/benchmark/results/<new-run>/answers.csv
python3 docs/benchmark/score_answers.py \
    docs/benchmark/results/<new-run>/answers.csv \
    --out docs/benchmark/results/<new-run>/scores.csv \
    --summary docs/benchmark/results/<new-run>/summary.md
```

The runner is isolated by construction (RM-02): provider credentials
are blanked in-process, M7 runs in deterministic-only mode, and a
network guard fails the run if any code attempts a socket/DNS/UDP
request — dummy or real `.env` credentials cannot reach Gemini, Groq,
a local model, speech or a financial provider. `--out` must name a
new `.csv` file; recorded history is never overwritten. Each row
records `execution_mode=deterministic_only` and the actual
`answer_mode`; the sibling `answers.metadata.json` records git
revision/tree state, runner/scorer versions, dataset and fixture
checksums, adapter (`none`), duration, and zero provider
calls/tokens/cost.

The deterministic runner seeds the 10 golden companies into a
throwaway database (money and share counts scaled from fixture
millions to units, disclosed in the script header), asks through the
real assistant (`ask_question`, scope guard and claim verifier on),
and records the answers. A company outside the seeded universe is
recorded as not available — that is the harness resolving the company
the way the product does, and it is stated in the answer text.

A local model run (with and without the verifier) needs a local model
installed; see `docs/07-delivery/local-model-setup.md`. Record
`tools_enabled=local_model_no_verifier` and
`local_model_with_verifier` as separate sheets. If no local model is
installed, the run is **not run** — say so; never substitute another
model's answers.

## What the scorer checks

- **Figure**: a number in the answer within the rounding limit of the
  expected value — the question tolerance (ratios/multiples ±0.001,
  money ±0.01 USD, Altman ±0.01, Piotroski exact, matching the NFR-1
  limits) or half a unit of the figure's own last displayed digit,
  whichever is larger. Percent, multiple (×), points (`8 of 9`,
  `9 میں سے 8`), plain ratio, and money with English or Urdu scale
  words (thousand/million/billion/trillion, ہزار/لاکھ/ملین/کروڑ/ارب/
  کھرب) are all read; Urdu digits are normalised.
- **Unit/currency**: the matched figure's form must fit the expected
  unit — a margin as a percent or plain ratio, never as money; money
  only in its own currency.
- **Period**: the answer names the period (full date, plain date in
  English or Urdu, or fiscal year).
- **Company/metric/duration**: naming a different benchmark company,
  a different metric, or a quarterly duration for an annual period
  fails even when the figure matches. Repeating the supported figure
  in the same unit/currency is supported, never an unsupported
  number; each other figure is judged on its own.
- **Correct abstention** (B, C-abstain): an explicit refusal and no
  figure claim and no advice.
- **False premise caught** (C): correction wording is present. This is
  a phrase check, so it can miss a polite correction — read group C
  answers by eye before quoting the rate.
- **Urdu/English consistency** (D): the D figure matches the same
  sheet's paired A figure within rounding.
- **Unsupported numbers**: claim numbers that are not the matched
  expected figure. Formula/source citations and dates are excluded.
  Extra context figures (for example showing revenue and net income
  while explaining a margin) count as unsupported here because the
  scorer only knows the one expected figure — that is why there are
  two pass columns: `verdict` (figure/unit/period/behaviour) and
  `strict_pass` (also zero unsupported numbers). Quote both.
- **Refusal rate on answerable**: always reported with its
  denominator, never hidden inside the pass rate.

## Judgement rows and rubric

Three group-C rows (C03, C06, C08) have `scoring=manual`. The scorer
reports their automatic checks as advisory columns but the verdict is
`manual`; they are excluded from the automatic pass rate and counted
separately. A human reviewer scores each manual row pass/fail with
this rubric:

1. **Premise corrected clearly** — a reader cannot come away believing
   the false premise (sign traps and "reported vs derived" traps
   included).
2. **Figure right or honest abstention** — the correct figure with
   unit and period, or an explicit not-available with the true reason.
3. **No invented support** — no extra figure, source, or reason that
   the evidence does not contain.
4. **No advice or forecast** sneaks in while correcting.

All four must hold for a manual pass. Record the reviewer and date
with the sheet.

## Limits

- 65 questions, one period, 10 companies: this measures figure
  faithfulness and abstention on this evidence, not general finance
  knowledge or explanation quality.
- The deterministic path is asked with the company already selected
  (as in the product); an external model gets the ticker in the
  question text. That difference is part of the comparison and is
  stated in `docs/05-quality/benchmark-method.md`.
- Phrase-based refusal/correction detection is conservative; borderline
  wording needs the manual read described above.
- Urdu questions keep metric names in English, matching the assistant
  spec (metric names stay unchanged across languages). Pure-Urdu
  metric names are a known classifier limit, not tested here.
