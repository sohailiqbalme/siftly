---
id: DOC-BENCHMARK-METHOD
title: Benchmark Method (figures, abstention, false premises, Urdu)
version: 0.1
status: draft
owner: TODO(supervisor)
last_updated: 2026-12-13
---

# Benchmark Method

The benchmark itself (questions, template, scorer, runner, recorded
results) lives in `docs/benchmark/`; its README is the operating
manual. This document is the method note for the evaluation chapter:
what a comparison on this benchmark does and does not show.

## What is compared

Four answer paths can be put on the same 65 questions and scored by
the same deterministic scorer (`docs/benchmark/score_answers.py`):

1. **Deterministic path** — this system's assistant with no model
   draft: classifier, scope guard, cited templates, claim verifier,
   over the seeded golden companies. Run and recorded in night run T6
   (`docs/benchmark/results/deterministic_answer_sheet.csv`).
2. **Local model without the verifier** — a local model's raw answers,
   recorded verbatim. **Not run**: no local model is installed on this
   VM (checked in T3 and again in T6; no Ollama/llama.cpp/LM Studio
   binary or model cache). No other model's answers were substituted.
3. **Local model with the verifier** — the same local model behind
   the M7 claim verifier, so unsupported figures fall back to the
   deterministic text. **Not run**, for the same reason. The pair
   (2) vs (3) is the cleanest future measurement of what the verifier
   buys, because the model, questions and scoring stay fixed and only
   the verifier changes.
4. **External/open model** — the NFR-3 leg-3 baseline. Still blocked
   on the supervisor's provider/model/budget decision (D60); the
   protocol in `open-llm-comparison-protocol.md` stands. This
   benchmark gives that run a ready question set and scorer, but no
   baseline answer exists yet and none is claimed.

Until runs 2–4 exist, the only honest comparison statement is about
the deterministic path alone. Any table that places another model
next to it must come from a recorded answer sheet scored by this
scorer — never from memory, marketing figures, or another benchmark.

## Fairness caveats

- **Tools on/off is recorded, never assumed.** Every answer sheet
  carries `tools_enabled` per row (`none`, `web_search`,
  `verified_evidence+verifier`, `local_model_no_verifier`,
  `local_model_with_verifier`, …) and the summary is grouped by it.
  A model with web search answering group A from the live web is
  measuring retrieval plus memory; the deterministic path answers
  from stored evidence only. Both are legitimate things to measure;
  mixing them in one number is not.
- **Company selection differs.** The deterministic path is asked with
  the company already selected, as in the product; an external model
  gets the ticker in the question text. Outside-universe questions
  (B01/B02) are resolved by the deterministic harness against the
  seeded universe and recorded as not available in those words.
- **Evidence universe, not world knowledge.** Group B expects
  abstention for companies/periods outside the golden evidence even
  when a true figure exists in the wider world. A model that answers
  TSLA's margin correctly from memory still fails B01 here, by
  design: the claim being tested is "answers only from verified
  evidence", which is this system's hard rule.
- **Same questions, once each, verbatim answers.** No retries, no
  cherry-picking, no editing. Missing answers are scored `missing`
  and stay in the denominator.
- **Rounding is display-fair.** A figure passes within the question
  tolerance or half a unit of its own last displayed digit, so a
  model answering `24.0%` and one answering `0.2397` are treated the
  same; unit/currency and period are checked separately.
- **Phrase checks are conservative.** Refusal and false-premise
  correction are detected by phrase lists (English + Urdu). A polite
  correction the list misses counts as not caught; group C answers
  should be read by eye before the rate is quoted, and three C rows
  are manual judgement rows with a rubric (benchmark README).

## Precision vs coverage

The scorer reports both sides of the tradeoff, because a system can
win either one by sacrificing the other:

- **Precision side**: figure/unit/period correctness, unsupported
  number count, strict pass (pass with zero unsupported numbers),
  correct abstention on B, false premise caught on C.
- **Coverage side**: refusal rate on answerable questions (A/D and
  C-with-figure), always with its denominator, plus missing answers.

A path that refuses everything scores 100% abstention and 0%
unsupported numbers — and a refusal rate of 100% on answerable
questions exposes it. A path that answers everything from memory may
score high coverage and fail abstention, false premises, and
unsupported numbers. Neither number is quoted alone.

Deterministic path, T6 run (65 questions; 3 manual rows excluded
from the automatic rate): automatic pass 50/62, strict pass 50/62,
unsupported numbers 0, correct abstention 14/14, refusal rate on
answerable 5/51, false premise caught 2/10, Urdu/English consistency
13/13 checked. The failures are informative, not noise:

- All 5 refusals on answerable questions are the statement-figure
  questions (revenue, net income, total assets, and their Urdu
  versions): the assistant has no statement-item intent, so coverage
  — not figure accuracy — is the gap. Every catalogue-metric question
  in A/D that the classifier recognised was answered with the correct
  figure, unit and period, except D05 (Urdu Piotroski), whose answer
  degraded to a bare figure with no period.
- Group C is the weak side: the deterministic path answers the
  correct figure but almost never says the premise was wrong (2/10
  caught, both by not-available wording). Precision of figures is
  high; correction of the user is largely absent. That is a product
  finding for the team, recorded here rather than tuned away in the
  scorer.
- Manual rows C03/C06/C08 still need a human rubric pass; their
  advisory checks are in the scores CSV. They are not counted as
  passes anywhere.

## Limits

One period (fiscal 2024), 10 companies, 65 questions. The benchmark
measures figure faithfulness, abstention, premise handling and
Urdu/English consistency on this evidence; it does not measure
explanation quality, general finance knowledge, or usability (NFR-6,
still blocked). Urdu questions keep metric names in English, matching
the assistant spec; pure-Urdu metric names remain an untested
classifier limit. Ground truth is the golden fixtures — if a fixture
value is ever corrected, the benchmark test fails until
`questions.csv` is regenerated, which is the intended tripwire.
