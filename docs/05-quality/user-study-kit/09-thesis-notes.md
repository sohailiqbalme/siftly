# Thesis notes — sentences that need real results first

**No study has run.** Until real participants have completed the study
and `analysis/user_study_analysis.py` has been run on the real filled
sheet, the thesis may describe the protocol and this kit, and must say
the study has not run yet. Every sentence below with a blank may only
be written after the real numbers exist, with the blanks filled from
the analysis report — never from the synthetic TEST ONLY sheet, never
from expectation.

## What can be written now (protocol only)

- "A user-study protocol and kit were prepared for NFR-6 (consent,
  task sheet, matched 10-question pre/post tests, ease/trust
  questionnaire, timing sheet and analysis script), targeting 10–15
  non-professional users and a bar of at least 80% of set tasks
  finished without help."
- "The user study itself has not run yet; recruitment is a supervisor
  decision (D61), so NFR-6 remains blocked and no usability result is
  claimed."
- "The analysis script was verified on a labelled synthetic sheet
  (TEST ONLY); those numbers are not study results."

## What can be written only after real results exist

Fill every blank from the analysis report on the real sheet, keeping
denominators beside every percentage:

- "___ participants (codes only, no names) took part: ___ in the
  system group and ___ in the comparison group, assigned by ___."
  (If there was no comparison group, say so; if assignment was not
  random, say so.)
- "System-group participants finished ___ of ___ attempted tasks
  without help (___%), which meets / does not meet the NFR-6 bar of
  80%." (Use the script's wording; if it does not meet the bar, write
  that plainly and discuss which tasks needed help.)
- "Median time for tasks 1–3 was ___ s on the system (n=___) and
  ___ s by hand from the filing (n=___); the median paired difference
  was ___ s (n=___ pairs)." (Add the known limit: the by-hand run came
  second, so knowing the answer may have helped it.)
- "Median pre-test score was ___/10 and median post-test score
  ___/10; the median gain was ___ (n=___ paired; Wilcoxon signed-rank
  p=___)." (Report the p-value as descriptive at this sample size.)
- "Questionnaire medians (1–5) were: find without help ___,
  understood the numbers ___, could see the source ___, trust through
  evidence ___, would use again ___ (n=___ each)."
- Comparison group only: "On the comparison website, participants
  finished ___ of ___ tasks without help (___%); median task time was
  ___ s and median gain ___ . Mann-Whitney U comparisons gave
  p=___ (completion), p=___ (gain) and p=___ (time), with
  rank-biserial effect sizes ___." (Add the fairness limits from
  `08-comparison-group-protocol.md`, including prior familiarity.)
- "The hardest parts reported were ___; requested changes were ___."
  (Anonymous quotes only, no identifying detail.)

## What must never be written

- Any usability percentage, time, gain, median or p-value before the
  real study has run — including numbers from the synthetic sheet,
  from a team member trying the tasks, or from a pilot that is not
  reported as a pilot with its own n.
- "Users found the system easy / trustworthy" as a finding without the
  questionnaire numbers and denominators behind it.
- "The system is better than [website]" as a general claim. At most:
  "for these ___ participants, on these tasks, …", with the limits.
- Anything that turns study results into investment advice, a company
  score, or a ranking. The study measures finding, understanding and
  checking figures — nothing about whether any company is a good
  investment.
- A participant's name, email, or any detail that could identify them,
  in the thesis, slides, or appendix. Codes only.

## Where the numbers go when they exist

Update, in the same change: the NFR-6 section of
`docs/05-quality/evaluation-report.md` (from Blocked to the measured
result, with the analysis log saved under `docs/05-quality/`),
`STATUS.md`, and decision D61 in
`docs/06-management/pending-decisions.md`. Keep the filled sheet
(codes only) with the project records so every thesis number can be
traced back to it.
