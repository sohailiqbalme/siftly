# m4_risk — module-owned tables: none (M4 writes the Step 1 tables).

"""M4 owns no database tables of its own. Risk findings, evidence records and
analysis snapshots live in the Step 1 tables (`risk_findings`,
`evidence_records`, `analysis_snapshots`), written by `repository.py` through
SQLAlchemy Core reflection (inserts only, never updates)."""
