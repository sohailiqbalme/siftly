# Evidence link audit — 2026-12-31

Generated 2026-12-31T17:17:13.890236+00:00 (offline validation only). 0 link(s) checked, 0 needing attention. Access-restricted links are reported for canonical-document fallback, never bypassed; PSX links are never fetched (no authorisation).

| Label | URL | Detail |
|---|---|---|
## Scope of this run

No production evidence URLs are stored in this repository: original-document
links are generated deterministically at runtime from trusted feed metadata
(`backend/app/core/evidence_links.py`), so there is no stored link list to
audit here and none was invented for this report. Builder/validator/fallback
behaviour is covered by `backend/tests/unit/test_evidence_links.py` and the
audit mechanics (timeout, bounded outage-only retries, per-host interval,
PSX never fetched, dated report) by `backend/tests/unit/test_link_audit.py`.

To audit real stored links, export them from the database as
`[{"url": ..., "accession": ..., "locator": ...}]` and run, from `backend/`:

    uv run python ../scripts/audit_evidence_links.py --input links.json --live \
        --out ../docs/evidence/link-audit-<date>.md

Live click-through in a browser, on a mobile device, and inside PDF/workbook
exports remains unverified (no browser/device/PDF-workbook evidence in this
environment); this audit does not claim it.
