# M3 — Financial analysis engine

Objective O3. Calculate deterministic metrics and trends from validated data.

Inputs: validated canonical data only (via `m2_validation/api.py`).
Outputs: 26 metric results (MET-001–MET-026) with trends and Evidence records,
persisted as immutable `MetricResult` rows under a new snapshot id per run.
