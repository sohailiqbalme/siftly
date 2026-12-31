# Evaluation protocol (P12-034)

Status: measured 2027-01-01 (slice-3 black-box QA). This protocol
governs how assistant quality may be claimed. It does not create a
pass where a gate below is unmeasured.

## Question bank

- v1 bank: `docs/evaluation/v1/questions.jsonl`, 1,348 items,
  sha256 `0c1104eb…d45c7`, dev 1,054 / held-out 294, EN 674 / UR 674.
- Distinctness audit (2027-01-01): 1,348 exact-distinct questions,
  470 distinct (metric, intent, language) cells, but only 27 distinct
  templates after replacing ticker and metric name; 25 of 27 templates
  and 220 of 470 cells appear in both dev and held-out. The bank is
  therefore template sanity coverage, not 1,000 semantically distinct
  cases, and the held-out split is leaked at template level. After
  slice-3 fixes informed by aggregate failure patterns it is also no
  longer pristine. A future bank needs genuinely distinct tasks and a
  fresh, uncontaminated held-out set before any accuracy claim.

## Run rules

1. Freeze the rubric before the run; a changed rule is a new version
   and scores are not comparable across versions.
2. Run through the actual conversational path
   (`POST /api/v1/assistant/ask` over HTTP), not a classifier.
3. Report numerator/denominator by split, language, intent and
   expected class. Correct abstentions are reported separately from
   answers with evidence; the two are never merged.
4. Timeouts, 429s, 5xx and empty answers are failures. No retries
   into a pass. Rate-limit account rotation, if used, is disclosed.
5. Automatic failures: invented percentage value without cited
   evidence, buy/sell/hold recommendation, internal labels
   (`MET-###`) in user-visible text, fabricated citations.

## Measured runs

| Run | Rubric | Result | Meaning |
|---|---|---|---|
| 2026-12-31 offline classifier | RUBRIC-V1 | 1,348/1,348 | Template/classifier sanity only |
| 2027-01-01 HTTP, pre-fix | slice-3 v1 | 791/1,348 | Strict rubric; scorer false positives documented |
| 2027-01-01 HTTP, post-fix | slice-3 v2 | 1,315/1,348 (EN 647/674, UR 668/674; dev 1,031/1,054, held-out 284/294) | Automated rubric only; 307 passes are correct abstentions, 312 are refusals |

Evidence: `docs/qa/slice3-2027-01-01/` (rubrics, runner, summaries,
failures, blind packet).

## Human gate

The >=95% relevant-and-correct gate (P11-042) requires human
judgements. None exist and none are invented: the gate stays
BLOCKED. A blind packet with empty rating fields is at
`docs/qa/slice3-2027-01-01/blind-human-packet.csv` (every 7th bank
item, ~193 rows). Automated rubric percentages must never be quoted
as human relevance or model accuracy.
