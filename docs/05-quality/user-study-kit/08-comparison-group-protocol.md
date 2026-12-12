# Optional comparison group — same tasks on a free public finance website

**Status: optional and not run.** The NFR-6 bar in
`../user-study-protocol.md` needs only the system group (10–15 target
users, ≥80% of set tasks finished with no help). This comparison group
is an optional extra that makes the results more informative: a second
group does the same tasks on a free public finance website instead of
the system. It needs supervisor agreement (D61) because it doubles the
recruitment or halves each group.

## Design

- **Same everything else.** Same consent (`01-consent.md`), same
  pre-test and post-test (`03`/`04`, marked with `05`), same six tasks
  in the same order, same help rule, same timing, same questionnaire
  (`06`, with the q5 wording note), same by-hand run afterwards, same
  participant bar (adult who follows listed companies, not a
  professional analyst, not a team member).
- **One website, chosen before the first session.** The facilitator
  picks one free public finance website that needs no account and no
  payment to see company figures, and records its name, URL and the
  date checked in the session notes. Every comparison participant uses
  that same website. Do not switch websites mid-study; if the site
  becomes unavailable, pause and record it rather than substituting.
  (The website is a study condition, not a data source for the system;
  the system's own data-source rules are unchanged.)
- **Company choice.** The participant still chooses one of the ten
  golden companies, so the by-hand filing and the answer-key figures
  stay comparable.

## Random assignment where possible

- Assign each consenting participant to `system` or `comparison` by a
  random method decided before recruitment: for example a shuffled set
  of sealed envelopes, or a random-number list generated in advance
  and followed in order. Record the method in the session notes.
- Do not let participants choose their group, and do not assign by
  convenience (for example "the system was busy, so website"). If
  random assignment proves impossible (for example only one device is
  available on a given day), record exactly what happened; the report
  must then describe the groups as non-randomised and the comparison
  as weaker evidence.
- Aim for balanced group sizes. With 10–15 participants in total, a
  split such as 7/7 or 8/7 is realistic; the analysis reports every
  denominator, so an unbalanced split is visible, not hidden.
- A participant does the study **once**, in one group only. Nobody does
  both tools: the second run would be helped by the first.

## Task wording changes (only these)

Read the six tasks from `02-task-sheet.md` with the tool name swapped:

1. "Search for [company] by name on [website] and open its company
   page." Done when the company page is on screen.
2. "Find the net margin for the latest period and say the value
   aloud." (If the website does not show net margin for that company,
   the participant saying so from what the site shows completes the
   attempt; record whether it was found without help, and note
   "not shown on site" — that is a finding about the website, recorded
   honestly, not a participant failure to hide.)
3. "Say where that number came from — which filing or source, and how
   it was calculated — using anything the website shows." Stop the
   stopwatch when the source is stated, or when the participant
   concludes the website does not show it. Record which happened.
4. "Find one risk-related fact or warning about this company on the
   website and name it." (Websites may not present risk findings the
   way the system does; "the website does not show one" stated from
   the screen completes the attempt and is noted.)
5. "Find the return on equity for this company on the website and read
   it aloud." (There is no assistant to ask; searching the site is the
   equivalent task. Note the difference in the report.)
6. "Compare one metric for this company with similar companies on the
   website, and say whether this company is above or below the middle
   value shown." (If the site shows a ranking instead of a median,
   the participant reports what is shown; note it. Our system shows
   median and range only, by design.)

The help rule, timing (tasks 1–3), by-hand run, and recording columns
are identical; the CSV `group` value is `comparison`, and
`system_seconds` holds the website task time for tasks 1–3 (the column
name is kept so one sheet and one script serve both groups — the
analysis report labels it "task time on the assigned tool").

## Fairness limits to state in any report

- The tasks were written for the system; tasks 4–6 have no exact
  website equivalent. The comparison is therefore "same goals, closest
  equivalent actions", not identical screens.
- A public website may show newer periods, different definitions, or
  figures with no visible source. Record the period and definition the
  participant actually saw when they differ.
- Prior familiarity favours the website: participants may already know
  it, while the system is new to everyone. Ask one extra question at
  consent — "Have you used [website] before?" — record yes/no in the
  session notes, and report the count.
- With about 7 participants per group, the two-group tests in
  `analysis/user_study_analysis.py` (Mann-Whitney U, Fisher exact) are
  descriptive. Report medians, denominators and effect sizes; a
  non-significant p-value is not proof the tools are equal, and a
  significant one is not proof the system is better for everyone.
- Never present the comparison as a ranking of products or as
  investment advice. It compares task completion, time, learning gain
  and reported trust for these participants only.
