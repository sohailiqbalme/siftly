# Answer key — facilitator only

*Do not show this file to participants. Mark each test out of 10
(1 point per question, no half points, no negative marking) and enter
`pre_score` / `post_score` in the results sheet.*

## How the two tests are matched

The pre-test and post-test measure the same ten constructs in the same
order, at the same difficulty: the same metric, the same kind of
interpretation, four options of the same kind, and the figure printed
in the stem. Only the company, the figure and the position of the
correct option change, so a gain cannot come from remembering an
answer letter or a number. There are no trick questions: every stem
states the formula, and every correct option is a plain reading of it.

| # | Construct | Pre-test | Post-test |
|---|---|---|---|
| 1 | Net margin as profit per $100 of sales | AAPL 24.0% | MSFT 36.0% |
| 2 | Gross margin vs net margin | MSFT 69.8% | NVDA 72.7% |
| 3 | Current ratio above/below 1 | AAPL 0.87 | MSFT 1.27 |
| 4 | Debt-to-equity per $1 of equity | MSFT 0.19 | NVDA 0.23 |
| 5 | ROE as profit per $100 of average equity | MSFT 37.1% | NVDA 91.5% |
| 6 | Sign of revenue growth | CAT −3.4% | AAPL +2.0% |
| 7 | Free cash flow margin per $100 of sales | AAPL 27.8% | MSFT 30.2% |
| 8 | Asset turnover per $1 of average assets | MSFT 0.53 | CAT 0.74 |
| 9 | What evidence/provenance lets you check | JNJ 15.8% | AMZN 9.3% |
| 10 | "Not available" means missing, not zero | CAT gross margin | AMZN gross margin |

Known limit, stated rather than hidden: question 3 and question 6
change direction between pre and post (below 1 → above 1; negative →
positive). That is the same reading skill, but if the team wants
identical direction it must change both tests together and re-check
the figures below — never change one test alone.

## Correct answers

| # | Pre-test | Post-test |
|---|---|---|
| 1 | B | C |
| 2 | A | B |
| 3 | C | A |
| 4 | A | D |
| 5 | D | A |
| 6 | B | C |
| 7 | C | B |
| 8 | B | D |
| 9 | A | B |
| 10 | D | A |

## Where every printed figure comes from (system's own data)

Each figure is the system's own golden-fixture value for that company
and period, rounded the way the system displays it (percent to one
decimal, ratio to two decimals). The exact stored value, metric id and
source filing are listed so the facilitator can verify a stem against
the system before the first session. Fixtures:
`backend/tests/fixtures/m3_golden/<ticker>.json`, `expected[<period>]`.

| Question | Company / period end | Metric | Exact fixture value | Printed | Source 10-K accession |
|---|---|---|---|---|---|
| Pre 1 | AAPL / 2024-09-28 | MET-005 net margin | 0.2397125576994386691728361911 | 24.0% | 0000320193-24-000123 |
| Pre 2 | MSFT / 2024-06-30 | MET-003 gross margin | 0.6976444382797137751813382724 | 69.8% | 0000950170-24-087843 |
| Pre 3 | AAPL / 2024-09-28 | MET-009 current ratio | 0.8673125765340831783754365277 | 0.87 | 0000320193-24-000123 |
| Pre 4 | MSFT / 2024-06-30 | MET-011 debt-to-equity | 0.1923069760165675271997228813 | 0.19 | 0000950170-24-087843 |
| Pre 5 | MSFT / 2024-06-30 | MET-006 ROE | 0.3713334737729092058141984411 | 37.1% | 0000950170-24-087843 |
| Pre 6 | CAT / 2024-12-31 | MET-001 revenue growth | −0.03356695496570235609901580674 | −3.4% | 0000018230-25-000008 |
| Pre 7 | AAPL / 2024-09-28 | MET-016 FCF margin | 0.2782538647435651540143465419 | 27.8% | 0000320193-24-000123 |
| Pre 8 | MSFT / 2024-06-30 | MET-017 asset turnover | 0.5304872968243954643186793329 | 0.53 | 0000950170-24-087843 |
| Pre 9 | JNJ / 2024-12-29 | MET-005 net margin | 0.1583634500850024205987322818 | 15.8% | 0000200406-25-000038 |
| Pre 10 | CAT / 2024-12-31 | MET-003 gross margin | `insufficient_data` (missing `gross_profit`) | not available | 0000018230-25-000008 |
| Post 1 | MSFT / 2024-06-30 | MET-005 net margin | 0.3595597294408498625174402950 | 36.0% | 0000950170-24-087843 |
| Post 2 | NVDA / 2024-01-28 | MET-003 gross margin | 0.7271757329043695216834641016 | 72.7% | 0001045810-24-000029 |
| Post 3 | MSFT / 2024-06-30 | MET-009 current ratio | 1.274954903181520680682598215 | 1.27 | 0000950170-24-087843 |
| Post 4 | NVDA / 2024-01-28 | MET-011 debt-to-equity | 0.2259062776304155614500442087 | 0.23 | 0001045810-24-000029 |
| Post 5 | NVDA / 2024-01-28 | MET-006 ROE | 0.9145807403309823445351034896 | 91.5% | 0001045810-24-000029 |
| Post 6 | AAPL / 2024-09-28 | MET-001 revenue growth | 0.02021994077514121345734897009 | +2.0% | 0000320193-24-000123 |
| Post 7 | MSFT / 2024-06-30 | MET-016 FCF margin | 0.3021801388696241055474416821 | 30.2% | 0000950170-24-087843 |
| Post 8 | CAT / 2024-12-31 | MET-017 asset turnover | 0.7396598950011412919424788861 | 0.74 | 0000018230-25-000008 |
| Post 9 | AMZN / 2024-12-31 | MET-005 net margin | 0.09287117197186653060776632981 | 9.3% | 0001018724-25-000004 |
| Post 10 | AMZN / 2024-12-31 | MET-003 gross margin | `insufficient_data` (missing `gross_profit`) | not available | 0001018724-25-000004 |

Definitions follow `docs/04-specs/formulas.md` (debt-to-equity uses
interest-bearing debt; ROE and asset turnover use two-period averages;
a missing reported line returns insufficient data, never a guess —
decision D9(b)).

## Marking rules

- A blank answer scores 0 for that question; note the blank in the
  session notes. Do not prompt for an answer after the test.
- If a participant writes two letters, that question scores 0 unless
  one is clearly crossed out.
- Do not explain correct answers between the pre-test and the tasks —
  that would teach the post-test. Explanations after the questionnaire
  are fine and kind.
- If the live system has moved to a newer period than the printed
  stems, the stems and this key still mark the tests consistently;
  record the difference in the session notes instead of editing a
  stem mid-study. Editing any stem means editing its pair and this
  table together, before the next participant, and noting the change.
