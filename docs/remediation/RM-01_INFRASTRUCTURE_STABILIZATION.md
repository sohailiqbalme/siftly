# RM-01 — Infrastructure Stabilization

**Date:** 2026-12-23  
**Baseline Commit:** `main` @ `e32e7b5` (matches `origin/main` `e32e7b5`; working tree had untracked `docs/audit/` only)  
**Scope:** Infrastructure and environment stabilization only (`AUD-001`, `AUD-019`, `AUD-037`, `AUD-017`, plus `AUD-043` verification). No financial calculations, DB schemas, AI logic, API contracts, or UI design modified.

## Root Causes & Before/After

| Issue | Severity | Confirmed Root Cause | Before | After | Status |
|---|---|---|---|---|---|
| `AUD-001` | P0 | `postgres:18` stores data under `/var/lib/postgresql/<major>/docker` and exits if mounted at `/var/lib/postgresql/data`; `staging-db` was missed when `db` was updated. | `fyp-staging-db-data:/var/lib/postgresql/data` | Moved to `docker-compose.staging.yml` with `fyp-staging-db-data:/var/lib/postgresql` | **VERIFIED** (RM-01B PG18 init, migrations, restart, recreate) |
| `AUD-019` | P1 | Docker Compose v5 evaluates `${STAGING_POSTGRES_PASSWORD:?...}` even for inactive `profiles: ["staging"]` services. | `docker compose config --quiet` exited `1` without staging secret | Staging separated into `docker-compose.staging.yml` (`name: siftly-staging`); dev never needs staging creds; staging rejects unset/empty password | **VERIFIED** (RM-01B matrix A–G + concurrent live stacks) |
| `AUD-037` | P2 | `docker-compose.yml` published `"8000:8000"`, `"5173:5173"`, and `"8080:8080"` without a host IP prefix, exposing dev services on all interfaces. | Host bind `0.0.0.0` / unspecified | All dev & staging host ports explicitly bind `127.0.0.1:`; container `0.0.0.0` preserved for Compose networking; mobile USB/LAN opt-in documented | **VERIFIED** (RM-01B live binds; physical device check N/A — no `adb`) |
| `AUD-017` | P1 | `infra/nginx-frontend.conf` omitted `client_max_body_size` (default `1m`) while voice uploads allow 5 MiB raw (`6,990,508` base64 chars + JSON ≈ 6.7 MiB, backend cap `8 MiB`). | Voice bodies >~750 KB rejected with nginx HTML `413`; connect/send timeouts unset | Route-scoped `client_max_body_size 8m` on `= /api/v1/assistant/transcribe` (`150s` read) and `~ ^/api/v1/assistant/companies/[^/]+/voice$` (`180s` read); default `/api/` keeps `1m` (`60s` read); `10s` connect / `60s` send | **VERIFIED** (RM-01B `nginx -t` + 15-case live proxy matrix) |
| `AUD-043` | P2 | Stale `node_modules/@siftly/` lacked `@siftly/shared` symlink added after Dec 11 install. | Initial `make check` exited `2` | `npm ci` restored workspace links; Node `v24.24.0` installed via `fnm` matching `.nvmrc`; lockfile unchanged | **VERIFIED** (RM-01B under Node `v24.24.0`) |

## Files Changed / Created
- Modified: `docker-compose.yml`, `.env.example`, `infra/nginx-frontend.conf`, `README.md`, `docs/07-delivery/deployment.md`, `STATUS.md`, `docs/audit/issues.json`, `docs/audit/17_COMPLETE_ISSUE_REGISTER.md`
- Created: `docker-compose.staging.yml`, `backend/tests/architecture/test_infra_config.py`, `docs/remediation/RM-01_INFRASTRUCTURE_STABILIZATION.md`

## Implementation Decisions
1. **Separate `docker-compose.staging.yml` (`name: siftly-staging`)** instead of weakening interpolation or adding dummy defaults. Guarantees zero credential coupling and prevents `backend` DNS-alias collision if dev and staging ever exist on the same host.
2. **Route-scoped Nginx `client_max_body_size 8m`** matching backend `_is_voice_body_path` (`config/rate_limits.yaml`: `1 MiB` global / `8 MiB` voice).
3. **Config-derived proxy timeouts:** `config/providers.yaml` sets `voice.groq.timeout_seconds: 60`, `max_retries: 1` (up to `120s`), plus `llm.total_budget_seconds: 22` → `150s` read on `/transcribe`, `180s` read on `/companies/{id}/voice`, `60s` read on `/api/`. No `add_header` added in `/api/` locations so server-level CSP/security headers inherit.
4. **Loopback-only host ports (`127.0.0.1:`)** with no insecure wildcard default variable. Physical mobile testing uses USB `adb reverse tcp:8000 tcp:8000` or the explicit opt-in LAN procedure in `mobile/README.md` step 4.
5. **Non-destructive PG18 migration note:** Added to `docs/07-delivery/deployment.md` (inspect volume, back up, restore into fresh `/var/lib/postgresql` mount; never `down -v` on data to keep).

## Regression Tests Added
[backend/tests/architecture/test_infra_config.py](file:///Users/canopus/FYP/siftly/backend/tests/architecture/test_infra_config.py):
- Dev Compose valid without and with `STAGING_POSTGRES_PASSWORD` (uses `--env-file /dev/null`, never reads real `.env`).
- Staging Compose rejects unset and empty `STAGING_POSTGRES_PASSWORD`.
- Dev Compose rejects missing `POSTGRES_PASSWORD`.
- Effective Compose JSON verifies `postgres:18` `/var/lib/postgresql` mount, distinct project names & volumes, no `env_file` on `staging-backend`, matching staging DB/backend password, no dev password leak, and `backend` alias scoping.
- Every published host port in dev and staging binds `host_ip == "127.0.0.1"`.
- Nginx braces, `server_tokens off`, `listen 8080`, route-scoped `1m`/`8m` matching `config/rate_limits.yaml` & `MAX_AUDIO_BASE64_LENGTH`, regex excludes `/ask`, grounded timeouts matching `config/providers.yaml`, forwarding headers preserved, no `add_header` inside `/api/`.
- FastAPI ASGI boundary tests on both `/api/v1/assistant/transcribe` and `/api/v1/assistant/companies/sec:0000320193/voice`: max-valid base64 JSON envelope passes (`401`, not `413`), `8 MiB + 1` rejected (`413 payload_too_large`).

## Verification & RM-01B Runtime Evidence (2026-12-23)
- **Environment:** macOS · Docker Engine `29.10.1` · Compose `v5.8.1` · Python `3.12.16` · `uv 0.13.10` · Node `v24.24.0` (`npm 11.21.3` via `fnm`, global default untouched) · Disk `7.1 GiB` free on `/`.
- **Existing user data untouched:** Existing `siftly_fyp-db-data` volume (inspected read-only: `/18/docker` PG18 layout) and 4 exited `fyp-*` containers were never modified or deleted. Runtime tests ran in disposable isolated projects (`rm01b-dev` on `15432`/`18000`/`15173`/`18080`, `rm01b-staging` on `15433`/`18001`/`18081`), cleanly removed afterwards (`down -v` on disposable stacks only).
- **Compose config matrix A–G:** All 7 matched expected exit codes (`0, 0, 0, 1, 0, 1, 1`).
- **Live Dev & Staging stacks (concurrent):** All 4 `rm01b-dev` containers and all 3 `rm01b-staging` containers started healthy side-by-side with zero `backend` alias collision; `/health` and `/api/v1/health` returned HTTP `200` directly and through Vite & Nginx proxies; all published host ports bound `127.0.0.1:`.
- **PostgreSQL 18.7 runtime tests:**
  - `data_directory = /var/lib/postgresql/18/docker`, mounted at `/var/lib/postgresql` on both stacks.
  - Alembic migrated clean DBs to `0010_m11_api_keys`.
  - Restart persistence (`RM01B_DEV`): survived `restart db` ✓
  - Container recreation (`--force-recreate --no-deps`): `RM01B_DEV` and `RM01B_STG` both survived ✓
  - Cross-environment isolation: dev saw `0` staging markers; staging saw `0` dev markers & `0` dev users; staging backend env contained only `APP_ENV`, `AUTH_COOKIE_SECURE`, `DATABASE_URL`, `FRONTEND_URL`, `GPG_KEY` (zero dev keys leaked); `0` password hits in container logs.
  - Backend read/write after DB recreation: `POST /api/v1/auth/login` returned HTTP `200`.
- **Nginx `1.30.9` validation:** `nginx -t` succeeded inside both `frontend-prod` and `staging-frontend` (only stock non-root `user` directive warning). Stopping `staging-backend` caused Nginx to return HTTP `504` after the `10s` `proxy_connect_timeout`.
- **Live Nginx → FastAPI → PG18 voice matrix (15 cases, zero paid STT credits):**
  - Register (`201`), Login (`200`), SPA `/#/docs` (`200`).
  - Unauth `/transcribe` & `/companies/sec:1/voice` → `401` (backend JSON).
  - Auth small WAV & near-max WAV (`6.65 MiB` JSON envelope) on both routes → `503 provider_unavailable` (backend JSON — proves proxy forwarding, auth, base64, and WAV validation succeeded).
  - Oversized `8.00 MiB + 100` on both voice routes → `413` (Nginx HTML).
  - Invalid base64, plain-text non-audio, and `> MAX_AUDIO_BASE64_LENGTH` (`6.67 MiB`) → `422 validation_error` (backend JSON).
  - Non-voice `/api/v1/auth/login` & `/api/v1/assistant/companies/sec:1/ask` (`1.00 MiB + 100`) → `413` (Nginx HTML — proves default `1m` cap intact).
  - Staging unauth `/transcribe` → `401` (backend JSON).
- **Remaining non-blocking notes:**
  - Physical Android device USB forwarding (`adb reverse`) could not be exercised (`adb` not installed / no phone attached).
  - Live paid STT (Groq Whisper) intentionally not invoked; `503` unconfigured response verified.
  - Known unrelated failures NOT addressed (out of RM-01 scope): `docs/benchmark/run_deterministic.py` LLM leak (`AUD-005`, RM-02), `score_answers.py` repeat count (`AUD-041`), 4 pytest `DeprecationWarning`s (`AUD-049`).

## Rollback
If needed before committing: `git checkout -- docker-compose.yml .env.example infra/nginx-frontend.conf README.md docs/07-delivery/deployment.md STATUS.md docs/audit/issues.json docs/audit/17_COMPLETE_ISSUE_REGISTER.md` and remove `docker-compose.staging.yml`, `backend/tests/architecture/test_infra_config.py`, and `docs/remediation/RM-01_INFRASTRUCTURE_STABILIZATION.md`. No database volumes or migrations are affected.

## Recommended Next Step
RM-01 is ready for closure and commit (after user review). Proceed to **RM-02** (`AUD-005`, `AUD-041`, `AUD-049`: benchmark isolation, scorer false positives, pytest deprecation warnings).
