# 17 — Complete Issue Register

Single canonical register. RM-02..RM-07 status annotations added 2026-12-23 (local, uncommitted; see docs/remediation/RM_02_TO_07_FINAL_REPORT.md); original finding text preserved. (machine-readable copy: [issues.json](file:///Users/canopus/FYP/siftly/docs/audit/issues.json)).
**Counts:** **P0 = 1 · P1 = 19 · P2 = 23 · P3 = 10 · Total = 53** (52 defects/gaps/env + 1 new-scope tracker `AUD-053`).

## P0 Critical (1)
| ID | Title | Module | Location | Req | Type |
|---|---|---|---|---|---|
| `AUD-001` | `staging-db` mounts `/var/lib/postgresql/data` with `postgres:18` | `infra` | `docker-compose.yml:127` | FR-24.7 | defect — **VERIFIED (RM-01B)** |

## P1 High (19)
| ID | Title | Module | Location | Req | Type |
|---|---|---|---|---|---|
| `AUD-002` | Daily LLM quota bypassed for all M8 assistant calls | `m7_explain_verify` | `m7_explain_verify/api.py:157,579-597` | NFR-9, FR-11 | defect — **VERIFIED (RM-03, local uncommitted)** |
| `AUD-003` | False-premise corrections & missing notes dropped on LLM response | `m8_assistant` | `m8_assistant/api.py:272-298,431-443` | FR-11, FR-12 | defect — **VERIFIED (RM-03, local uncommitted)** |
| `AUD-004` | `query_guard` only runs on `unmatched`; bypasses & summary dumps | `m8_assistant` | `m8_assistant/api.py:854-888` | FR-13 | defect — **VERIFIED (RM-03, local uncommitted)** |
| `AUD-005` | `run_deterministic.py` ignores `--out` and hits live `.env` LLM keys | `benchmark` | `docs/benchmark/run_deterministic.py` | NFR-3 | defect — **VERIFIED (RM-02, local uncommitted)** |
| `AUD-006` | `sic_sectors.yaml` lacks `Financials`; bank Altman Z exclusion fails | `m3_analysis` | `config/sic_sectors.yaml:16-18` | FR-4 | defect — **VERIFIED (RM-06, local uncommitted; Visa 7389 Unknown by design)** |
| `AUD-007` | 10-Q cash flows store 6m/9m YTD alongside 3m income items | `m1_acquisition` | `edgar_parser.py:412-413` | FR-2..4 | defect — **PARTIAL (RM-06, local uncommitted; legacy duration-unknown)** |
| `AUD-008` | `metric_results` lacks `period_type`; trend reload mixes periods | `m3_analysis` | `0002_m2_canonical_model.py:194-213` | FR-4 | defect — **PARTIAL (RM-04, local uncommitted; Postgres unverified)** |
| `AUD-009` | M3 prior lookup & M4 `RULE-005` bridge missing/gap periods | `m3`, `m4` | `m3/domain/engine.py:44-48` | FR-4, FR-5 | defect — **VERIFIED (RM-06/07, local uncommitted)** |
| `AUD-010` | `RULE-007` suppresses rev/OCF leg when receivables missing | `m4_risk` | `rule_007_sales_cash_divergence.py:62-73` | FR-5 | defect — **VERIFIED (RM-07, local uncommitted)** |
| `AUD-011` | Unchecked negative denominators/equity/EPS/EBITDA/prior NI & tax rate | `m3`, `m4` | `growth.py:26-34`, `rule_003:72` | FR-4, FR-5 | defect — **VERIFIED (RM-06/07, local uncommitted)** |
| `AUD-012` | `evidence_records` widths (`120/255/64`) < contract (`1000/1000/256`) | `m2_validation` | `0002_m2_canonical_model.py:177-181` | FR-9 | defect — **PARTIAL (RM-04, local uncommitted; Postgres unverified)** |
| `AUD-013` | `MacroService` 300s neg cache drains BLS 25/day quota | `m1_acquisition` | `macro_service.py:134` | FR-24.3 | defect — **PARTIAL (RM-05, local uncommitted; frontend labels pending)** |
| `AUD-014` | `DUPLICATE_PRICE_BAR` key & `VAL-015` near-breakeven false errors | `m2_validation` | `rules_consistency.py:201-212,293-330` | FR-3 | defect — **VERIFIED (RM-05, local uncommitted)** |
| `AUD-015` | `allow_token_attempt` keys by `hash_token(token)` (brute force) | `m11_accounts` | `rate_limiter.py:72` | FR-19.10, 23.7 | defect |
| `AUD-016` | M1–M7 ingest/compute/LLM/read routes unauthenticated (`D54`) | `m1..m7` | `m7_explain_verify/router.py:30-79` | FR-19.9, 20.2 | gap |
| `AUD-017` | nginx omits `client_max_body_size` (1 MB vs 5 MB voice upload) | `infra` | `infra/nginx-frontend.conf` | FR-16 | defect — **VERIFIED (RM-01B)** |
| `AUD-018` | Mobile blockers (no `android/`/`ios/`, `127.0.0.1`, SecureStore, timeout, `found[0]`) | `mobile` | `mobile/src/api/config.ts:12` | FR-15, FR-16 | gap |
| `AUD-019` | `docker compose config` fails without `STAGING_POSTGRES_PASSWORD` | `infra` | `docker-compose.yml:122,149` | FR-24.7 | defect — **VERIFIED (RM-01B)** |
| `AUD-020` | Hardcoded `market_code="US"` in frontend `resolveOrIngestCandidate` | `frontend` | `frontend/src/api/client.ts:401` | Rule 5, FR-29 | defect |

## P2 Medium (23)
| ID | Title | Module | Location | Req |
|---|---|---|---|---|
| `AUD-021` | M5 peer comparison omits currency & unit checks | `m5_peers` | `comparison.py:85-95` | FR-8 — **VERIFIED (RM-07, local uncommitted)** |
| `AUD-022` | M5 aborts whole comparison/metric on 1 missing peer | `m5_peers` | `m5_peers/api.py:121-122` | FR-8 — **VERIFIED (RM-07, local uncommitted)** |
| `AUD-023` | `export_report_bundle` queries live M2 statements for `prior2` | `m6_evidence` | `export_bundle.py:183-185` | FR-9 |
| `AUD-024` | ORM-only immutability; M1 overwrites statements in place | `m1, m2, m6` | `m1/repository.py:322-375` | FR-9 — **PARTIAL (RM-04, local uncommitted; Postgres triggers unverified)** |
| `AUD-025` | Schema UQ/FK/index/precision gaps in `0002_m2_canonical_model` | `m2_validation` | `0002_m2_canonical_model.py` | FR-3, FR-9 — **PARTIAL (RM-04, local uncommitted; Postgres unverified)** |
| `AUD-026` | SEC EDGAR float `response.json()`, no cap, 5-chunk truncation | `m1_acquisition` | `sec_edgar_client.py:129,194` | FR-2, 24.3 — **VERIFIED (RM-05, local uncommitted; fake-transport)** |
| `AUD-027` | `edgar_parser` skips `/A` amendments, 1970 fallbacks; list `items` | `m1_acquisition` | `edgar_parser.py:14,219,647` | FR-2, FR-3 — **VERIFIED (RM-05, local uncommitted; live SEC not run)** |
| `AUD-028` | `RULE-008` fires on default `price=none`; M4 `period_end` collision | `m4_risk` | `rule_008_data_quality.py:55-60` | FR-5 — **VERIFIED (RM-07, local uncommitted)** |
| `AUD-029` | Hardcoded thresholds/versions violate Rule 10 | `m1..m5` | `rules_consistency.py`, `comparison.py`, `outcome.py` | Rule 10, FR-6 — **VERIFIED (RM-06/07, local uncommitted)** |
| `AUD-030` | `line_item` skips LLM; `_verify` omits `periods`; `*_source` bug | `m7, m8` | `m8/api.py:201-206,514-552` | FR-11, FR-12 — **VERIFIED (RM-03, local uncommitted)** |
| `AUD-031` | Urdu/Roman-Urdu/USD-hardcode gaps in `premise`/`scope_guard`/`classifier` | `m7, m8` | `premise.py:293-301` | FR-13, FR-17 |
| `AUD-032` | Verifier checks numbers only, not semantic metric meaning (`A10`) | `m7_explain_verify` | `verifier.py` | FR-11, NFR-3 |
| `AUD-033` | Register 409 enumeration, non-expiring API keys, `DevEmailSender` only | `m11_accounts` | `auth_service.py:78-82,224-226` | FR-19, 22.4 |
| `AUD-034` | CSV export `_safe_cell` skips `"-"` and `item.value` | `m6_evidence` | `export_csv.py:40-44` | FR-23.2 |
| `AUD-035` | In-memory rate limiters/quotas; active-key memory unbounded | `core, m1` | `core/security.py:157-189` | FR-23.7, 24.3 |
| `AUD-036` | `db_backup.py` missing manifest warn, no PG pre-backup, URL scrub | `scripts` | `scripts/db_backup.py:315,367-397` | FR-24.4 |
| `AUD-037` | `docker-compose.yml` binds dev ports `8000/5173/8080` to `0.0.0.0` | `infra` | `docker-compose.yml:59,78,94` | FR-23 — **VERIFIED (RM-01B)** |
| `AUD-038` | Client gating mismatch, raw `fetch` download, incomplete no-sample scan | `frontend, mobile` | `client.ts:1301-1325` | FR-15, 19.9 |
| `AUD-039` | Web voice/storage/locale/hardcoded-source defects | `frontend` | `useVoiceInput.ts:68,156` | FR-16, FR-17 |
| `AUD-040` | Permanent table caches, BEA unverified live, 4 unsigned items, Piotroski 5/7 | `m1..m4` | `named_models.py:62,64` | FR-2..4 — **PARTIAL (RM-04/05/06, local uncommitted; BEA live unverified)** |
| `AUD-041` | `score_answers.py` repeat false positive & widespread doc drift | `docs` | `score_answers.py`, `rtm.md`, etc. | FR-21.6 — **VERIFIED (RM-02, local uncommitted)** |
| `AUD-042` | External `.src/build_srs.py` stale risk | `docs` | `STATUS.md:41-42` | FR-21..24 |
| `AUD-043` | Stale local `node_modules` missing `@siftly/shared` (fixed via `npm ci`) | `workspace` | `node_modules/@siftly` | NFR-7 — **VERIFIED (RM-01B; Node 24.24.0)** |

## P3 Low (10)
`AUD-044` OpenAPI securitySchemes/M11 errors · `AUD-045` M8 bounds/empty-transcript/`id()` · `AUD-046` prompt role delimiter · `AUD-047` profile audit/IP-keyed user actions/`Permissions-Policy`/CORS · `AUD-048` minor backend hygiene (8 items) · `AUD-049` 4 pytest `DeprecationWarning`s — **VERIFIED (RM-02; already fixed at HEAD)** · `AUD-050` frontend/mobile/run.sh hygiene & duplication · `AUD-051` explicit `ANSWER/CONFLICT/ABSTAIN` enum · `AUD-052` minor doc/policy conflicts · `AUD-053` master-scope gaps (`PSX`, `FR-25..30`, `RS-1`).

Full root causes and acceptance criteria for every row are in [issues.json](file:///Users/canopus/FYP/siftly/docs/audit/issues.json).
