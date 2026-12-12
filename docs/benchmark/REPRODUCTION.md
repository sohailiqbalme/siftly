# Reproduction guide: benchmark, evidence bundles, recompute

How an outside reader reproduces this project's recorded numbers from
a fresh clone — the benchmark scores, and any exported evidence
bundle's figures. Nothing here needs a paid key, a live provider, or
the raw share price (withheld under the free-provider non-display
terms, D99). Educational only; no advice is produced by any step.

## 0. Fresh clone setup

```sh
make setup          # backend (uv) + frontend/mobile (npm) dependencies
make check          # full local gate: format, lint, types, import
                    # boundaries, backend + frontend + mobile tests,
                    # OpenAPI/types drift. Must exit 0 before quoting
                    # any number below.
```

Record the commit you reproduced from (`git rev-parse --short HEAD`)
next to every number you quote. The recorded night-run logs in
`docs/05-quality/` name their HEAD the same way.

## 1. Reproduce the benchmark scores

The benchmark is 65 fixed questions (A answerable figures, B
unanswerable, C false-premise traps, D Urdu versions) over the 10
golden companies, scored by a standard-library scorer. Method and
limits: `docs/benchmark/README.md` and
`docs/05-quality/benchmark-method.md`.

```sh
# Deterministic assistant path (this system, verifier on):
cd backend && uv run python ../docs/benchmark/run_deterministic.py
cd ..
python3 docs/benchmark/score_answers.py \
    docs/benchmark/results/deterministic_answer_sheet.csv \
    --out docs/benchmark/results/deterministic_scores.csv \
    --summary docs/benchmark/results/deterministic_summary.md
```

This rewrites the recorded answer sheet, scores and summary in
`docs/benchmark/results/`. Compare against the recorded log
`docs/05-quality/night-t6-benchmark-2026-12-13.txt` (HEAD `9180a74`):
automatic pass 50/62, strict pass 50/62, unsupported numbers 0,
correct abstention 14/14, refusal on answerable 5/51, false premise
caught 2/10, Urdu/English consistency 13/13 checked. If your numbers
differ, the code or fixtures changed since that HEAD — say which
commit you ran; do not silently update the recorded log.

Ground truth cannot drift silently: a test re-derives every expected
value from the golden fixtures.

```sh
cd backend && uv run pytest -q tests/evaluation/test_benchmark_scorer.py
```

To score another model or system, answer `questions.csv` into the
`answer_sheet_template.csv` columns (one fresh session per question,
nothing else given unless it is a declared tools run), then run the
same scorer command on your sheet. Three group-C rows are manual
judgement rows with the rubric in the README; they never count in the
automatic rate. A local-model run needs a local model installed
(`docs/07-delivery/local-model-setup.md`); if none is installed the
run is **not run** — never substitute another model's answers.

## 2. Export an evidence bundle

A persisted report snapshot is the saved analysis. With the backend
running and a logged-in session (login is required — the
saved-analysis rule; the bundle itself contains no user data):

```sh
# JSON (full record) and CSV (flat, one row per figure input):
curl -b cookies.txt -OJ \
  "$BASE/api/v1/evidence/companies/$COMPANY_ID/reports/$REPORT_ID/export.json"
curl -b cookies.txt -OJ \
  "$BASE/api/v1/evidence/companies/$COMPANY_ID/reports/$REPORT_ID/export.csv"
```

Or use the **Evidence bundle (JSON)** / **Evidence bundle (CSV)**
buttons on the company report screen (English and Urdu).

The bundle carries: every figure with formula id and version, every
input with its source filing, period and filed date, rule findings
with threshold version, validation results, the data-quality report,
peer median/range, and machine-readable notices
(`educational_only_no_advice`, `raw_close_withheld_non_display`).
Price metrics carry the calculated figure plus provider/as-of
labelling only — the raw close is never exported (D99).

## 3. Recompute a bundle

```sh
cd backend && uv run python ../scripts/recompute_from_bundle.py /path/to/bundle.json
cd backend && uv run python ../scripts/recompute_from_bundle.py /path/to/bundle.json --json
```

Every non-price metric is recomputed from the bundle's own inputs
with the real formula code and compared at the stored precision
(6 decimal places). Exit codes: `0` no mismatches, `1` mismatches
found (tampered value/input, status that no longer follows, unknown
formula version, evidence/figure disagreement, or a leaked raw
close), `2` bundle unreadable.

Price metrics (MET-020/021/022/023/025) are reported as
`not_recomputable_withheld_close`: their input close is withheld by
design, so the script verifies the price labelling instead of
guessing a price. That is an honest limit of the export, stated in
every run's summary — quote the not-recomputable count beside any
"recomputes clean" claim.

## 4. What reproduction does not prove

- The benchmark measures figure faithfulness and abstention on 65
  questions over 10 companies and one period — not general finance
  knowledge or explanation quality.
- A clean recompute proves the bundle's figures follow from its
  inputs under the named formula version. It does not prove the
  inputs match the original filings; that is the ingestion/validation
  pipeline's evidence (filing reference + filed date per input).
- No local-model or external-model comparison is recorded until a
  real answer sheet exists and is scored by the same scorer.
