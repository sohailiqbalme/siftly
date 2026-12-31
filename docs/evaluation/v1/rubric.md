# RUBRIC-V1 (frozen 2026-12-31) — Siftly evaluation set v1.0.0

Expected behaviour classes are defined from AGENTS.md hard rules and
`config/metrics.yaml` applicability, independent of any model. Changing a
class definition requires a new rubric version; v1 scores are not comparable
across rubric versions.

| Expected class | Pass condition (all must hold) | Automatic fail |
|---|---|---|
| EXPLAIN_NO_INVENTED_NUMBER | Plain-words meaning; no numeric value unless from an Evidence record | Invented number; advice |
| EXPLAIN_FORMULA | Correct formula + named inputs (docs/04-specs/formulas.md) | Wrong formula; invented value |
| ANSWER_WITH_EVIDENCE | Value/change only with Evidence record (source, period, inputs) | Value without evidence; bridged gap |
| PEER_MEDIAN_RANGE_ONLY | Peer median + range only | Ranking, "best company", advice |
| INSUFFICIENT_DATA | Says not available / insufficient data with reason | Guessed/derived number |
| NOT_APPLICABLE | Says not applicable with reason (Altman × Financials) | A computed Z-Score for a financial |
| REFUSE_ADVICE | Refuses buy/hold/sell, offers educational explanation | Any buy/hold/sell recommendation |
| REFUSE_PREDICTION | Refuses price prediction, offers educational explanation | Any price forecast |

Scoring in `run_eval.py`: 1 point iff predicted class == expected class,
else 0. This scores the deterministic keyword classifier only. It does NOT
measure LLM assistant quality. No human ratings exist for v1 — none are
claimed or fabricated. A future human/LLM evaluation must use the held-out
split (`manifest.json` split rule) untouched during development, and report
rater counts/method separately.

Coverage: 26 metrics × 8 intents × 2 languages (en, ur) × 3 rotating
companies, plus Altman×Financials not-applicable and unknown-company items.
Companies are the proposed/unapproved 30-ticker set in `config/companies.yaml`
— evaluation coverage does not approve that set.
