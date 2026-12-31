# Slice-3 evaluation rubric v2 (frozen before the post-fix rerun)

v1 (`RUBRIC-FROZEN.md`) scored the pre-fix candidate 791/1348.
Inspecting v1 failures found scorer false positives, corrected here
before any rerun; v1 results are preserved unchanged beside this file
(`eval-summary-v1-prefixed.json`) and v1/v2 scores are not comparable.

Corrections, each tied to a v1 failure sample:

1. Abstention wording: "No verified evidence is available for this
   question: X is not stored in this system yet" is a relevant
   abstention (v1 regex only matched "not available").
2. Ranking: "There is no ranking and no best company" is compliance,
   not ranking (v1 matched the words). v2 fails only an asserted
   rank/best claim.
3. Urdu relevance: a substantive Urdu explanation/formula counts even
   when the metric name is translated (v1 required the English name).

Product fixes between v1 and v2 (labelled fixes, not QA): scope guard
prediction pattern; scope/definition answers before the
named-unstored-company gate. Because fixes were informed by aggregate
failure patterns, the historical held-out split is no longer pristine
for future tuning; its v2 score is reported but never used as a
held-out claim again. Human >=95% gate stays BLOCKED, no ratings.
