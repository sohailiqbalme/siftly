# Implementation Change Plan (from finalized decisions)

No code/config was changed in this documentation slice. Each step below is
a separate owner-approved change; RM-08 and FR-25–FR-30 implementation are
**not** in this plan. Order matters: golden + commit decisions first, so
thesis numbers can be finalized against a committed tree.

| Step | Change | Files (expected) | Verification | Gate |
|---|---|---|---|---|
| 1 | Accept golden AMZN/MSFT/NVDA expected values + calculator conventions | `backend/tests/golden/` fixtures, `m3_golden_calc.py` | Independent calc `--check` 10/10, golden suite | Owner (D) |
| 2 | Commit RM-02–RM-07 tree; push only on separate approval | Whole working tree | `make check` incl. drift on committed tree | Owner (D) |
| 3 | Activate D103: set 7 values, Financials exclusion on RULE-001/003/004 threshold legs, `source` labels, `threshold_version` 0.1.0-provisional → 0.2.0, remove TODO(supervisor) | `config/risk_rules.yaml`, risk tests (replace null-pinning test with value-pinning), `docs/04-specs/risk-rules.md` | Risk suites, boundary tests (equality passes; RULE-005 exact-N fires), benchmark re-run | Owner (D) for activation; values already decided (A) |
| 4 | Activate D102: `lookback_days: 365`, status/version bump, neutral EN/UR wording check | `config/risk_rules.yaml` (OBS-001 block), filing-event tests, risk-rules.md | Cutoff/window/dedupe/amendment-link tests; empty-result wording | Owner (D) |
| 5 | Decision-authority comment cleanup: D22 peers status, rate-limit/auth provisional labels, VAL-* markers | `config/peers.yaml`, `config/rate_limits.yaml`, validation code comments | Config validation tests; no behaviour change | Team (B), with step 2/3 commit |
| 6 | Scope wording sync: AGENTS/charter US-first → equal-market, charter success criteria + FR-25–30 proposed status | `AGENTS.md`, `docs/00-charter/charter.md`, README if applicable | Docs review; SRS Word conflicts reported, not overwritten | Owner (D) |
| 7 | D54 read-endpoint gating decision + implementation | M1–M7 routers or documented public-read design, auth tests | Security suites, FR-19/FR-20 traceability | Team decision (B), owner-approved change |
| 8 | External verification: PostgreSQL 18 matrix, BEA live shape, Docker compose/E2E, native mobile run | No repo change unless defects found | Evidence artifacts under `docs/remediation/artifacts/` | Owner (keys/machine access) |
| 9 | Thesis insertion of amendment package + final numbers | Thesis .docx (outside repo) | Formatting/citation/cross-reference check, claims audit re-run | Owner (D); supervisor submission approval (E) |

Explicitly excluded: RM-08+, FR-25–FR-30 build, PSX adapter build (gated on
PSX permission), RS-1, broker/commercial work, scraping, new metrics,
sector-specific threshold tables, paid providers.
