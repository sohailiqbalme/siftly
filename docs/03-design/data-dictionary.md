# Data Dictionary

Generated 2026-12-31 from ORM `__tablename__` declarations (Phase 12, P12-032).
Column-level detail, precision, immutability and migration history live in
[database.md](database.md); this index exists so every table has one findable owner.
Regenerate the table list with `python3 scripts/qa_phase11_inventory.py`.

22 tables. Roles: `User`, `Admin` (users.role); anonymous access is limited to public cover/docs/health surfaces.

| Table | Owning module | Declared in |
|---|---|---|
| `analysis_snapshots` | m2_validation | `backend/app/modules/m2_validation/models/analysis_snapshot.py` |
| `api_keys` | m11_accounts | `backend/app/modules/m11_accounts/models.py` |
| `assistant_history` | m8_assistant | `backend/app/modules/m8_assistant/models.py` |
| `companies` | m2_validation | `backend/app/modules/m2_validation/models/company.py` |
| `evidence_records` | m2_validation | `backend/app/modules/m2_validation/models/evidence_record.py` |
| `exchanges` | m2_validation | `backend/app/modules/m2_validation/models/market.py` |
| `filing_event_checks` | m1_acquisition | `backend/app/modules/m1_acquisition/models.py` |
| `filing_events` | m1_acquisition | `backend/app/modules/m1_acquisition/models.py` |
| `financial_statements` | m2_validation | `backend/app/modules/m2_validation/models/financial_statement.py` |
| `instruments` | m2_validation | `backend/app/modules/m2_validation/models/company.py` |
| `login_audit` | m11_accounts | `backend/app/modules/m11_accounts/models.py` |
| `markets` | m2_validation | `backend/app/modules/m2_validation/models/market.py` |
| `metric_results` | m2_validation | `backend/app/modules/m2_validation/models/metric_result.py` |
| `one_time_tokens` | m11_accounts | `backend/app/modules/m11_accounts/models.py` |
| `peer_comparisons` | m2_validation | `backend/app/modules/m2_validation/models/peer_comparison.py` |
| `price_bars` | m2_validation | `backend/app/modules/m2_validation/models/price_bar.py` |
| `record_validation_statuses` | m2_validation | `backend/app/modules/m2_validation/models/validation_outcome.py` |
| `reports` | m6_evidence | `backend/app/modules/m6_evidence/models.py` |
| `risk_findings` | m2_validation | `backend/app/modules/m2_validation/models/risk_finding.py` |
| `user_sessions` | m11_accounts | `backend/app/modules/m11_accounts/models.py` |
| `users` | m11_accounts | `backend/app/modules/m11_accounts/models.py` |
| `validation_runs` | m2_validation | `backend/app/modules/m2_validation/models/validation_outcome.py` |

Migrations: `backend/alembic/versions/0001`–`0015` (see interface inventory
`docs/qa/phase11-13/interface-inventory.json` for the exact list). Applied migrations
are never edited; corrections ship as a new migration (AGENTS.md).
