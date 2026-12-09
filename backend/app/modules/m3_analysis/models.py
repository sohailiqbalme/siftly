# m3_analysis — module-owned tables: none (M3 writes the Step 1 tables).

"""M3 owns no database tables of its own. Metric results, evidence records and
analysis snapshots live in the Step 1 tables (`metric_results`,
`evidence_records`, `analysis_snapshots`), written by `repository.py` through
SQLAlchemy Core reflection (inserts only, never updates)."""
