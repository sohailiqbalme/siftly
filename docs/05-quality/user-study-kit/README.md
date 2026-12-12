# User-study kit (NFR-6) — ready to run, not yet run

**Status: no study has run.** No participants have been recruited, no
tasks have been attempted, no times have been recorded, and no pass rate
exists. This kit is the material Sohail (or a facilitator) needs to run
the study later, under the protocol in
[`../user-study-protocol.md`](../user-study-protocol.md) (10–15 target
users, about 45 minutes each, success bar: at least 80% of set tasks
finished with no help). Recruitment and timing are the supervisor
decision D61 — this kit does not change that.

Nothing in this kit is investment advice, a company score, or a ranking.
The study measures whether people can find a figure, understand what it
means, and check where it came from.

## Files, in the order a session uses them

| File | Who sees it | When |
|---|---|---|
| `01-consent.md` | Participant | First, before anything else |
| `03-pre-test.md` | Participant | Before touching the system |
| `02-task-sheet.md` | Facilitator reads; participant hears | The six set tasks + timing |
| `04-post-test.md` | Participant | After the tasks |
| `06-questionnaire.md` | Participant | Last |
| `05-answer-key.md` | Facilitator only | Marking pre/post tests afterwards |
| `timing-sheet.csv` | Facilitator | One row per participant, filled during/after |
| `07-google-form-layout.md` | Facilitator | Optional: build the forms from this layout |
| `08-comparison-group-protocol.md` | Facilitator | Optional: second group on a free public finance website |
| `09-thesis-notes.md` | Team | Sentences that may only be written after real results exist |
| `../../../analysis/user_study_analysis.py` | Facilitator | Analysis of the filled sheet |

## Session order (about 45 minutes)

1. Consent (`01-consent.md`). Assign a participant code (P01, P02, …).
   No name goes on any sheet or form.
2. Pre-test (`03-pre-test.md`), closed book, about 5 minutes. The
   figures are printed in each question, so no system access is needed.
3. The six tasks (`02-task-sheet.md`) on one golden company
   (AAPL, MSFT, NVDA, GOOGL, JNJ, JPM, BAC, AMZN, CAT, GE), chosen by
   the participant. Time tasks 1–3 as one system time. A task finished
   with facilitator help counts as **not finished without help**.
4. By-hand timing: the same net-margin-and-source work from the
   company's 10-K filing with a calculator, timed the same way. It
   happens after the system run so the system time is not helped by
   knowing the answer. If it cannot be done, record it as missing —
   never estimate a time.
5. Post-test (`04-post-test.md`), same constructs as the pre-test with
   different companies/figures, about 5 minutes.
6. Questionnaire (`06-questionnaire.md`).
7. Fill one row of `timing-sheet.csv` (copy the header into a working
   file first; the shipped file is a header only and must stay that way
   in the repo). Mark the tests with `05-answer-key.md` and enter
   `pre_score` / `post_score` out of 10.

## Before the first session — facilitator checks

- [ ] Supervisor has confirmed the recruitment pool and session plan
      (D61). Target user: an adult who follows listed companies and
      reads company results, not a professional analyst, not a team
      member.
- [ ] The system runs and the ten golden companies open correctly.
- [ ] The figures printed in the pre/post tests still match the
      system's own data for the stated period (see
      `05-answer-key.md` — each figure cites its fixture cell). If the
      live system has moved to a newer period, the printed figure is
      still the question stem and the key still marks it, but say so in
      the session notes; do not silently swap figures.
- [ ] One printed consent, pre-test, post-test and questionnaire per
      participant (or the Google Forms built from
      `07-google-form-layout.md`), the company's 10-K, a calculator, a
      stopwatch.
- [ ] If the comparison group is used: read
      `08-comparison-group-protocol.md` first, including random
      assignment.

## After the sessions — analysis

```bash
python3 analysis/user_study_analysis.py <filled-sheet>.csv
```

The script reports completion without help (with denominators), median
times, pre/post gain (median, mean, Wilcoxon signed-rank), Likert
medians with distributions, and — when both groups exist — a two-group
Mann-Whitney U comparison with effect sizes, plus Fisher's exact test
on pooled task counts. The test choices and their reasons are in the
script header and printed in the report.

The only filled sheet in the repo is
`analysis/synthetic_user_study_TEST_ONLY.csv`: invented rows that exist
to test the script. Its filename contains "synthetic", so the script
prints a TEST ONLY banner. **Never report synthetic numbers as study
results, and never rename that file to remove the warning.** Real
results go in a new file outside this kit's shipped templates, with
participant codes only.

## Honesty rules for whoever runs it

- A task finished with help is recorded `0`, not rounded up.
- Missing times/scores/answers stay blank; the analysis shows missing
  counts. Nothing is estimated or back-filled.
- Report every denominator (tasks attempted, pairs, answers) beside
  every percentage, median and p-value.
- With 10–15 participants, p-values are descriptive. A non-significant
  result is reported as such; it is not proof of no difference.
- Thesis wording comes from `09-thesis-notes.md` only after real
  results exist.
