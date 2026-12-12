---
id: DOC-USER-STUDY-PROTOCOL
title: User Study Protocol (NFR-6)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-13
---

# User Study Protocol (NFR-6)

## Status: protocol only — no study has run yet
This document is the protocol for the NFR-6 user study. It was written
in Step 12 so a stranger could run the study from it. **No study has
run yet: no participants have been recruited, no tasks have been
attempted, no times have been recorded, and no pass rate exists.**
Running the study needs 10–15 real target users — that is the BLOCKED
item in the evaluation report (`TODO(supervisor)`: who recruits them,
and when).

## Participant bar
- **10 to 15 target users.** A target user is an adult who follows
  listed companies and reads company results, but is not a professional
  analyst and not a member of the FYP team. The supervisor confirms the
  exact recruitment pool before the study runs.
- Each participant uses the system alone, on their own device, in one
  sitting of about 45 minutes.
- Participation is voluntary. No personal data is kept beyond the
  timing sheet and the questionnaire answers, and no name is attached
  to a result in the report.

## Task script (the set tasks)
The facilitator reads each task aloud, then says nothing else unless
the participant asks for help — a task finished with help counts as
**not finished** for the 80% bar. The company for every task is one of
the ten golden companies (AAPL, MSFT, NVDA, GOOGL, JNJ, JPM, BAC, AMZN,
CAT, GE), chosen by the participant.

1. **Find a company.** Search for the company by name and open its
   analysis. Done when the analysis dashboard is on screen.
2. **Read one metric.** Find the net margin for the latest period and
   say the value aloud. Done when the value is stated.
3. **Check the evidence.** Open the evidence for that metric figure and
   say where the number came from (filing and formula). Done when the
   source is stated.
4. **Read the report.** Open the company report and name one risk
   finding in it. Done when a finding is named.
5. **Ask the assistant.** Ask "What is the return on equity?" and read
   the answer. Done when the answer is shown.
6. **Compare with peers.** Open the peer comparison for one metric and
   say whether the company is above or below the peer median. Done when
   the comparison is stated.

## Questionnaire (ease of use and trust)
After the tasks, each participant answers on a 1–5 scale (1 = strongly
disagree, 5 = strongly agree), plus two open questions:
1. I could find the figure I needed without help.
2. I understood what each number meant.
3. I could see where each number came from.
4. I trust the numbers shown, because I can check their evidence.
5. I would use this system again to look at a company.
6. Open: What was the hardest part?
7. Open: What would you change?

## Timing sheet (first look vs by hand)
For each participant, record two times for the same company:
- **System time:** from the cover page to stating the net margin and
  its source (tasks 1–3 above), timed with a stopwatch.
- **By-hand time:** the same work done by hand — the participant reads
  the same figures from the company's 10-K filing and a calculator,
  timed the same way. The by-hand run happens after the system run, so
  the system time is not helped by knowing the answer.
- Record both times per participant, then report the median of each and
  the difference. No time is invented: a missing by-hand time is
  recorded as missing, not estimated.

## Success bar (NFR-6)
At least 80% of the set tasks are finished with no help, across all
participants (tasks finished with no help ÷ tasks attempted). Ease of
use and trust are recorded with the questionnaire and reported as they
are — no pass bar is invented for them. The first-look time is
recorded and compared with the by-hand time as above.

## Materials the facilitator needs
- The running system (web or mobile), one golden company per
  participant, the company's 10-K filing (the same filing the golden
  fixtures cite), a calculator, a stopwatch, one printed timing sheet
  and one printed questionnaire per participant.

## Ready-to-run kit (night run T8, 2026-12-13)

The materials for running this protocol are prepared in
`docs/05-quality/user-study-kit/`: consent text, facilitator task
sheet, matched 10-question pre/post tests with a facilitator answer
key (figures from the system's own golden data), the 1-5 ease/trust
questionnaire, a Google-Form-ready layout, a header-only timing-sheet
CSV, an optional comparison-group protocol (same tasks on a free
public finance website, random assignment where possible), and thesis
notes listing sentences that may only be written after real results
exist. The analysis script is `analysis/user_study_analysis.py`
(completion without help, median times, pre/post gain, Likert medians,
two-group Mann-Whitney U / Fisher exact with reasons), verified only
on the labelled synthetic TEST ONLY sheet. Preparing the kit does not
change the status above: **no study has run yet**, and recruitment
remains the supervisor decision D61.
