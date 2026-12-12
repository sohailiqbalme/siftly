# HUMAN TODO — night run `night-run-1` (only Sohail can do these)

Ordered checklist. Nothing here was done for you: no keys were created, no
model was run, no study was run, nothing was pushed or uploaded. Full
record: `NIGHT_REPORT.md`. Work top to bottom; each item says why it
matters and the exact command or file.

## 1. Review the branch before anything else

```sh
cd ~/workspace/fyp-ai-investment-analysis
git status
git log --oneline origin/main..night-run-1
git diff origin/main...night-run-1 --stat
git tag --list 'night-*'
```

- [ ] Read `NIGHT_REPORT.md` (final section first, then per task).
- [ ] Spot-check diffs per task, e.g. `git diff night-T9-done..night-T10-partial`
      (T10) and `git show <commit>` for any commit you question.
- [ ] Confirm the thesis file outside the repo:
      `~/workspace/your_files/fyp-thesis/FYP_Thesis_v2.docx`
      (original untouched; changes listed in `CHANGES_TO_THESIS.md`).

## 2. Create provider keys yourself and put them in `.env` only

Follow `docs/07-delivery/provider-setup.md` exactly (signup steps, no
billing/card, Pakistan signup availability unverified — if a signup is
region-blocked, record it and stop; no VPN circumvention).

- [ ] Copy `.env.example` to `.env` if `.env` does not exist. Never commit `.env`.
- [ ] `GEMINI_API_KEY` (primary LLM) and `GROQ_API_KEY` (backup LLM + voice).
- [ ] `BEA_API_KEY` (macro). `BLS_API_KEY` optional.
- [ ] Price keys only if you decide to: `TWELVE_DATA_API_KEY` or
      `MASSIVE_API_KEY`. Do **not** create Alpha Vantage, Finnhub, Stooq or
      Alpaca keys for this project (T4 terms verdict in
      `docs/04-specs/data-sources.md`).
- [ ] Restart the backend after adding keys, then run the post-key smoke
      checklist in `docs/07-delivery/provider-setup.md`. Until then every
      keyed provider is fixture-tested only (D98) — do not claim live.

## 3. B2 warning: do not enable a price provider for a demo yet

- [ ] Keep `PRICE_PROVIDER=none` (shipped default) until the supervisor/B2
      confirms the demo scope. Twelve Data and Massive free terms are
      internal/personal-use only; showing calculated figures to other
      people (panel, testers) may need written permission or a paid plan,
      and some price metrics can reverse-engineer the close. Detail:
      `docs/04-specs/data-sources.md` (T4 section) and
      `docs/07-delivery/provider-setup.md`.
- [ ] Only after that confirmation: set `PRICE_PROVIDER` in `.env`
      (env wins over `config/providers.yaml`), restart, and smoke-test.

## 4. Run one real local model check (T3)

Setup: `docs/07-delivery/local-model-setup.md` (check model
availability/licence yourself; small ~3B/~4B/~7-8B classes listed).

```sh
ollama pull <model-name>
ollama serve
# set config/llm.yaml local: enabled true, model name, loopback URL
# select it in config/providers.yaml (llm.primary or llm.backup: local)
printf 'What is a current ratio in plain words?\n' > /tmp/question.txt
scripts/run_local_model_check.sh /tmp/question.txt
```

- [ ] Confirm the saved log in `docs/05-quality/local-model-check-*.txt`
      shows answered-and-verified (exit 0), not "not run".
- [ ] If it fails or blocks (exit 2), keep the log — that is the result.
      Do not claim a real local model works until this passes.

## 5. Collect and score frontier / local benchmark answers (T6)

Method and fairness rules: `docs/benchmark/README.md` and
`docs/05-quality/benchmark-method.md`. Ask each of the 65 questions in
`docs/benchmark/questions.csv` exactly as written, once, fresh session;
record answers verbatim in `docs/benchmark/answer_sheet_template.csv`
columns with the real model name/version/date and `tools_enabled`.

```sh
cp docs/benchmark/answer_sheet_template.csv /tmp/frontier_answer_sheet.csv
# fill /tmp/frontier_answer_sheet.csv by hand from the real answers
python3 docs/benchmark/score_answers.py /tmp/frontier_answer_sheet.csv \
    --out /tmp/frontier_scores.csv --summary /tmp/frontier_summary.md
```

- [ ] One sheet per path: frontier model, `local_model_no_verifier`,
      `local_model_with_verifier`. Never compare tools-on with tools-off
      without saying so.
- [ ] Do the manual rubric pass for rows C03, C06, C08 (they count as
      passes nowhere until a human judges them).
- [ ] Deterministic baseline already recorded: automatic pass 50/62
      (`docs/benchmark/results/`). No substitute answers, ever.

## 6. Run the user study (T8, NFR-6)

Kit: `docs/05-quality/user-study-kit/` (start at its `README.md`).

- [ ] Supervisor confirms participants/recruitment and whether the
      comparison group is used (D61) before recruiting anyone.
- [ ] Consent per participant (`01-consent.md`); codes only, no names in
      results, no email/audio/video.
- [ ] Run the six tasks (`02-task-sheet.md`): help = not finished without
      help; stopwatch tasks 1–3; by-hand run after; missing time stays blank.
- [ ] Pre/post tests (`03-`/`04-`), questionnaire (`06-`), forms from
      `07-google-form-layout.md` if used.
- [ ] Analyse the filled sheet (real rows only — never the synthetic one):

```sh
python3 analysis/user_study_analysis.py <filled-sheet>.csv
```

- [ ] Only then write results into the thesis (`09-thesis-notes.md` says
      which sentences need real numbers first).

## 7. Supervisor questions, bundled (ask in one sitting)

- [ ] **OBS-001 / D102** (T5): approve the filing-event observation scope
      and wording; do amendments (`NT 10-K/A`, `NT 10-Q/A`, `8-K/A`) count;
      should `lookback_days` replace null; does it belong in SRS/thesis?
      (`docs/06-management/pending-decisions.md` §24)
- [ ] **Risk thresholds** (T10A): every threshold in
      `config/risk_rules.yaml` is still null, so every finding tile says
      "the limit for this check is not set yet". Ask for the numbers (or
      confirm they stay unset): current/quick ratio minimums, net margin
      minimum, debt-to-equity maximum, interest coverage minimum, FCF
      margin minimum, margin-pressure periods in a row. Setting them is a
      config edit only — distances then appear automatically.
- [ ] **B2 price provider / demo scope** (item 3 above) and **B3 LLM/cost**
      and **voice** direction, as already prepared in the supervisor report.
- [ ] **Thesis Table 2.1 row update** (T9): the row still carries old
      counts (1128/330/97/11, verifier 243/243) because no official page
      was re-verified that night. Decide: update it to the final gate
      numbers or leave it, and verify reference [47] wording
      (`CHANGES_TO_THESIS.md`).
- [ ] **wrong_period period-provenance** (T2): a correct figure labelled
      with the wrong period passes the verifier (9/10 planted cases
      caught). Decide what period data Evidence should carry and which
      displayed dates are legitimate, then the fix can be built and the
      planted test flipped.
- [ ] Eight-chapter thesis structure confirmation (B15) if still open.

## 8. Thesis placeholders and source logs

- [ ] Fill the 38 `[PLACEHOLDER` + 9 `[TO FILL AFTER RUN: ...]` markers in
      `FYP_Thesis_v2.docx` only from real runs: user study (item 6),
      frontier/local benchmark (item 5), real local model (item 4), live
      LLM after keys (item 2). Each marker names the log path to cite.
- [ ] Keep every dated log in `docs/05-quality/` as the source for thesis
      numbers; update gate counts to the FINAL gate (see `NIGHT_REPORT.md`)
      if you quote them.
- [ ] Spot-check TOC/LOF/LOT page numbers in Word (LibreOffice pagination
      may differ by a page).
- [ ] Sync the SRS Word file where the night run changed documented
      behaviour (alternate-tag disclosure T1, OBS-001 T5, distance-to-limit
      T10A) — Word file wins on conflict; it was not edited overnight.

## 9. Docker verify on the Mac

No Docker on the night VM; this has never run there.

```sh
docker compose up --build frontend-prod
# open the served frontend, check landing + company + assistant screens
docker compose down
```

- [ ] Also verify Postgres behaviour and Urdu RTL in a real browser, and
      apply migrations `0007`, `0008`, `0009` wherever a real database
      lives (`cd backend && uv run alembic upgrade head`). Code tolerates
      their absence, but distances/filing events/item sources only persist
      with them.

## 10. Merge / push decision (yours alone)

Branch `night-run-1` is local only; nothing was pushed. Tags:
`before-night-run`, `night-T1-done` … `night-T9-done`,
`night-T10-partial`, `night-run-complete`.

```sh
git rev-list --count origin/main..night-run-1
git log --oneline origin/main..night-run-1
```

- [ ] Decide: merge `night-run-1` into `main`, cherry-pick parts, or keep
      it as a branch. Check `main` has not moved on the Mac first
      (`git fetch` only when you decide to; the night run never fetched).
- [ ] Push only on your explicit go, branch and tags together if you want
      the tags kept: `git push origin night-run-1 --tags` (example only —
      run it yourself when decided).
- [ ] After any push, watch GitHub CI: it has not run on this branch.
