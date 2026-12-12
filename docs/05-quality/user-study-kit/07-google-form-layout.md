# Google Form layout (optional alternative to paper)

Build **three** forms from this layout — Pre-test, Post-test,
Questionnaire — or one form with three sections used at three
different times. Three separate forms are safer: a participant cannot
scroll ahead to the post-test during the pre-test, and the facilitator
controls when each link is opened.

This file is a layout to copy from. No form has been created by the
team yet, and creating one is the facilitator's step at study time.

## Settings for every form (privacy first)

- **Do not collect email addresses.** Turn off "Collect email
  addresses" and "Send responders a copy". The consent promises no
  email is collected.
- **Do not ask for a name anywhere.** The only identifier is the
  participant code the facilitator assigns (P01, P02, …).
- Limit to 1 response: **off** (participants may share a device; the
  code, not the account, identifies a response). Do not require sign-in.
- Shuffle question order: **off** (pre and post must stay in matched
  construct order). Shuffle options: **off** (option order is part of
  the matched design in `05-answer-key.md`).
- Progress bar: on. Confirmation message: "Thank you. Please tell the
  facilitator you have finished."
- After the study, export responses to CSV, check the codes match the
  timing sheet, then delete the form responses if the supervisor's
  data-handling decision requires it. Record what was done.

## Form 1 — Pre-test

Title: `Reading company figures — part 1`
Description: copy the participant instructions from `03-pre-test.md`
(10 questions, figure printed in each question, no pass mark, nothing
is investment advice).

| # | Question text | Type | Required | Options |
|---|---|---|---|---|
| 0 | Participant code (given by the facilitator) | Short answer | Yes | — |
| 1–10 | Copy each stem from `03-pre-test.md` exactly, including the bold figure | Multiple choice | Yes | The four options A–D, copied exactly, in order |

Do not turn on quiz mode / automatic marking: scores are marked by the
facilitator with `05-answer-key.md`, and participants must not see
correct answers between the pre-test and the tasks.

## Form 2 — Post-test

Title: `Reading company figures — part 2`
Description: copy the participant instructions from `04-post-test.md`.

Same structure as Form 1: participant code (short answer, required),
then the ten stems and options from `04-post-test.md` exactly, multiple
choice, required, no quiz mode.

## Form 3 — Questionnaire

Title: `Ease of use and trust`
Description: "Please answer about the tool you just used. There are no
right or wrong answers."

| # | Question text | Type | Required | Options / scale |
|---|---|---|---|---|
| 0 | Participant code (given by the facilitator) | Short answer | Yes | — |
| q1 | I could find the figure I needed without help. | Linear scale | Yes | 1–5, 1 = strongly disagree, 5 = strongly agree |
| q2 | I understood what each number meant. | Linear scale | Yes | 1–5, same labels |
| q3 | I could see where each number came from. | Linear scale | Yes | 1–5, same labels |
| q4 | I trust the numbers shown, because I can check their evidence. | Linear scale | Yes | 1–5, same labels |
| q5 | I would use this system again to look at a company. | Linear scale | Yes | 1–5, same labels (comparison group: "this website" — use a separate form copy or note the wording in the session notes) |
| 6 | What was the hardest part? | Paragraph | No | — |
| 7 | What would you change? | Paragraph | No | — |

## From form exports to the analysis sheet

The analysis script reads one row per participant with the columns of
`timing-sheet.csv`. The facilitator merges by participant code:

1. Mark Form 1 / Form 2 exports with `05-answer-key.md` →
   `pre_score`, `post_score` (out of 10).
2. Copy Form 3 q1–q5 into `q1` … `q5`. Keep the two open answers in
   the session notes file (codes only); the script ignores extra
   columns, so they may also stay in the CSV under clear headings.
3. Add the facilitator-recorded columns (`group`, `company_ticker`,
   `task1_without_help` … `task6_without_help`, `system_seconds`,
   `byhand_seconds`) from the task sheet.
4. Check: one row per code, no duplicate codes, no name or email
   column. Then run
   `python3 analysis/user_study_analysis.py <filled-sheet>.csv`.

If a code in a form export matches no timing-sheet row (or the
reverse), resolve it from the session notes before analysing — never
guess which participant a response belongs to, and never drop a row
silently. Unresolvable rows are reported as excluded, with the reason.
