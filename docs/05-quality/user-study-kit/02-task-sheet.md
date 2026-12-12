# Task sheet — facilitator script (system group)

*For the optional comparison group, use the same six tasks with the
wording changes in `08-comparison-group-protocol.md`.*

## Setup

- Participant code: ________  Company chosen by the participant
  (one of AAPL, MSFT, NVDA, GOOGL, JNJ, JPM, BAC, AMZN, CAT, GE):
  ________
- The participant uses the system alone, on their own device where
  possible, starting from the cover page.
- Read each task aloud exactly as written, then say nothing else unless
  the participant asks for help.
- **Help rule:** any facilitator help on a task (pointing, hinting,
  answering a "where is…?" question) means that task is recorded as
  **not finished without help** (`0`), even if the participant then
  completes it. Encouragement ("take your time") is not help.
- Record `1` = finished with no help, `0` = attempted but not finished
  without help, blank = not attempted. Never leave an attempted task
  blank, and never record a task that was not attempted as `0`.
- Note the participant's exact words for tasks 2, 3, 4 and 6 in the
  session notes (not in the CSV), so a wrong-but-confident answer is
  visible in the report.

## Timing (tasks 1–3 = the system time)

Start the stopwatch when you finish reading Task 1. Stop it when the
participant states the source in Task 3. That total is
`system_seconds`. Do not stop the clock for help — help changes the
task score, not the time. If tasks 1–3 are not completed, record the
time as blank (missing), not as the time when you gave up, and note
why in the session notes.

## The six tasks

1. **Find a company.** "Search for [company] by name and open its
   analysis."
   Done when the analysis dashboard for that company is on screen.
2. **Read one metric.** "Find the net margin for the latest period and
   say the value aloud."
   Done when the value is stated. (Facilitator: check it against the
   screen, not against memory; note the stated value and period.)
3. **Check the evidence.** "Open the evidence for that net margin
   figure and say where the number came from — which filing, and how
   it was calculated."
   Done when the source is stated. Stop the stopwatch here.
4. **Read the report.** "Open the company report and name one risk
   finding in it."
   Done when a finding is named. (If the report honestly shows no
   finding for this company, "there is no finding shown" is the
   correct completion — record `1` and note it.)
5. **Ask the assistant.** "Ask the assistant: *What is the return on
   equity?* and read the answer."
   Done when the answer is shown. (An honest "not available" answer
   with a reason also completes the task; note which happened.)
6. **Compare with peers.** "Open the peer comparison for one metric and
   say whether this company is above or below the peer median."
   Done when the comparison is stated. (The system shows median and
   range only — there is no ranking to find. If no peer comparison is
   available for the chosen metric/company, the participant saying so
   from what the screen shows completes the task; note it.)

## By-hand timing (after the six tasks)

- Give the participant the same company's 10-K filing (the filing the
  golden fixtures cite for that company) and a calculator.
- Say: "Now do the same work by hand: find the net margin for the same
  period from this filing, and say which figures you used and where
  they are in the filing."
- Time it the same way; record `byhand_seconds`. The by-hand run is
  after the system run so the system time is not helped by knowing the
  answer. (The reverse help — knowing the answer helps the by-hand
  run — is a known limit; it is stated in the thesis notes, not hidden.)
- If the by-hand run cannot be done (no filing, no time), leave
  `byhand_seconds` blank. A missing time is recorded as missing, never
  estimated.

## Recording checklist (one CSV row per participant)

`participant_code, group=system, company_ticker,
task1_without_help … task6_without_help, system_seconds,
byhand_seconds, pre_score, post_score, q1 … q5`

Fill the row in a working copy of `timing-sheet.csv`. The shipped
`timing-sheet.csv` in this kit is a header-only template; keep it that
way in the repo.
