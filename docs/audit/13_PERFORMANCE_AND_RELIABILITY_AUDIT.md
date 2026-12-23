# 13 — Performance & Reliability Audit

## Measurements Available (Strictly Distinguished by Environment)
- **Local SQLite unit/eval suite (no live external calls):** Historical T2 (`evaluation-report.md:37`) — saved report max `0.023s`, new analysis max `0.020s`, assistant p90 `0.031s`.
- **Mac Docker + PostgreSQL 18 QA (historical, `docs/05-quality/docker-verification.md:27-31`):** `POST /analysis` max **16.80s**, 10× concurrent `GET /evidence` max **4.95s** (wall `5.51s`, right at the 5s NFR-2 ceiling), `POST /assistant/ask` median `1.06s`. *Do not generalize SQLite timings to Postgres production.*
- **Current audit local test run:** backend 1,507 tests `152.85s`, M3/M4/M5 coverage subset `66.32s`, frontend build `4.34s`, mobile Vitest `22.55s`, Playwright smoke `40.3s`.
- **Frontend bundle size:** Vite warned on chunks >500 kB: `index` (`597.04 kB`, gzip `174.36 kB`) and `recharts` (`698.03 kB`, gzip `193.39 kB`).

## Reliability & Performance Issues Identified
1. **`AUD-001` (P0) & `AUD-019` (P1):** `staging-db` Postgres 18 mount crashes on startup; default `docker compose config` fails without `STAGING_POSTGRES_PASSWORD`.
2. **`AUD-017` (P1):** `nginx-frontend.conf` omits `client_max_body_size` (1 MB default) vs 5 MB raw (~6.7 MB base64) voice uploads → HTML 413 failures.
3. **`AUD-013` (P1):** `MacroService` 300s negative cache on `stale_observation`/`implausible_value` can exhaust BLS's 25/day quota in ~2h.
4. **`AUD-035` (P2):** In-memory rate limiters, quotas, macro/directory caches, and circuit breakers reset on restart and do not coordinate across workers.
5. **Sync blocking retries (`core/http_client.py:94`):** `time.sleep` inside worker thread up to `2 × 60s` on `Retry-After` can tie up uvicorn sync worker pool threads under provider 429s.
6. **Redundant DB work:**
   - `m8_assistant/api.py:786,866` call `result_period_types` unconditionally, followed by another full `list_valid_statements` read in `explain_evidence`.
   - `m4_risk/repository.py:65-106` inserts `evidence_records` and `risk_findings` row-by-row instead of bulk executemany.
   - `m1_acquisition/filing_event_repository.py:39` runs uncached `sa.inspect(bind).get_table_names()` on every call.
7. **Concurrent write race:** `m2_validation/repository.py:378` computes `max(validated_at)+1us` without a row lock.
8. **Nginx timeouts:** `infra/nginx-frontend.conf` leaves `proxy_connect_timeout` / `proxy_send_timeout` at default 60s.
9. **Observability & Ops:** Structured JSON logging with `X-Request-Id` and `/health` booleans exist; **missing** centralized metrics/alerting, uptime probes, off-site encrypted backup scheduling, and hosted staging (`D63`). `local` LLM provider is omitted from `/health` (`AUD-048`).
