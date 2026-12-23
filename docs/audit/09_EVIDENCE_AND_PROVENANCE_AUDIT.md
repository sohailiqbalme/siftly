# 09 — Evidence & Provenance Audit

## What `Evidence` Stores vs What Is Missing
`backend/app/contracts/evidence.py` stores: `source`, `filing_or_field`, `formula`, `inputs` (capped at 256 keys, `share_price`/`*.share_price` redacted to `"withheld"`), `timestamp` (UTC calculation time), `version`, `result`, `output_label`, `contract_version`.

**Missing directly on `Evidence` (only enriched via live M2 joins or `EvidenceContext`):**
- `company_id`, `market_code`, distinct `provider` field
- original document URL, page number (XBRL tags exist only optionally as `current.*_source` in `inputs`)
- `period` / `duration` (`period_type` / YTD vs standalone)
- publication / `filed_at` date and retrieval timestamp (distinct from calculation `timestamp`)
- `currency` and `unit`
- separate `formula_version` vs `risk_rule_version` (collapsed into `version`)
- `peer_group`, `snapshot_id`, and `verification_status`

## Traceability & Reproducibility Check
- **D29 numeric comparison:** `provenance.py`, `number_match.py`, and `scripts/recompute_from_bundle.py` properly compare numeric values at `Decimal("0.000001")` (`ROUND_HALF_UP`), not raw strings.
- **Recomputation bundle (`export.json` / `export.csv`):** Authenticated (`require_current_user`), D99-redacted (`share_price == "withheld"` enforced in contracts), recomputable via `scripts/recompute_from_bundle.py` for all non-price metrics.
- **What changes historical reports / bundles today?**
  1. **Restatements / re-ingest (`AUD-023`, `AUD-024`):** `export_report_bundle` (`m6/domain/export_bundle.py:183-185`) fetches **live M2 statements** for provenance and `prior2` inputs (Piotroski 3-period inputs are not frozen inside the snapshot), AND `m1/repository.py:322-375` overwrites `financial_statements` rows in place!
  2. **Threshold / formula changes:** Safe on persisted `reports` JSON (threshold version & values stored inside findings), **except** ORM-only immutability (`AUD-024`) does not prevent Core/raw SQL updates.
  3. **DB truncation risk (`AUD-012`):** `evidence_records.{source,filing_or_field,version}` column widths (`120`/`255`/`64`) are smaller than the contract bounds (`1000`/`1000`/`256`).
  4. **Incomplete provenance check (`AUD-048`):** `check_evidence` (`provenance.py:18`) checks only 5 text fields + result match; skips `timestamp`, `inputs`, `output_label`, `contract_version`.
  5. **CSV injection (`AUD-034`):** `export_csv.py:40-44` (`_safe_cell`) neutralizes `=`, `+`, `@`, `\t`, `\r`, but **omits `"-"`** and is not applied to `item.value`.
