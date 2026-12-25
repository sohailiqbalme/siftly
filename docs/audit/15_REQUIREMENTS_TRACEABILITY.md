# 15 — Requirements Traceability & Scope Conflicts

## FR-1 through FR-24 & NFR-1 through NFR-10
| Req | Status in Repo | Key Audit Notes / Gaps |
|---|---|---|
| FR-1 | Implemented | Search degradation fixed (`e9d661e`, `4a096db`); US SEC EDGAR only |
| FR-2 | Partial | SEC EDGAR filings live; price provider=`none` (`B2`); **PSX absent**; `AUD-007`/`026`/`027` |
| FR-3 | Implemented | `VAL-001..015`; defects `AUD-014`, `AUD-029`, `AUD-040` |
| FR-4 | Implemented | 26 formulas + trends; defects `AUD-006`/`007`/`008`/`009`/`011` |
| FR-5 | Implemented | 8 rules + OBS-001; defects `AUD-009`/`010`/`011`/`028`; **all 7 thresholds `null` (`D103`)** |
| FR-6 | Implemented | `config/risk_rules.yaml`; hardcoded constants remain (`AUD-029`) |
| FR-7 | Implemented | Sector peer suggestions + manual selection |
| FR-8 | Implemented | Median/range only (no ranking); defects `AUD-021`/`022`/`029` |
| FR-9 | Implemented | `Evidence` + immutable snapshots; defects `AUD-012`/`023`/`024`/`025` |
| FR-10 | Implemented | `CompanyReport` + chart series + per-figure evidence + JSON/CSV export |
| FR-11 | Partial | Real LLM failover + verifier; defects `AUD-002`/`003`/`030`/`032` |
| FR-12 | Partial | Classifier + line items + history; defects `AUD-003`/`030`/`031`/`051` |
| FR-13 | Partial | Scope guard + `query_guard`; defects `AUD-004`/`031` |
| FR-14 | Implemented | Shared EN/UR `app.educationalNotice` |
| FR-15 | **Partial** | Mobile lacks `android/`/`ios/`, auth screens, ingest/export/OBS-001, debounce/429 (`AUD-018`, `AUD-038`) |
| FR-16 | **Partial** | Web voice works (except nginx 1 MB cap `AUD-017`); **mobile recording/playback absent** (`D55`) |
| FR-17 | Implemented (gaps) | 1,538/1,538 EN/UR keys exact parity; Urdu gaps in `premise`/`scope_guard`/`classifier` (`AUD-031`) |
| FR-18 | Implemented | Zero AI/sparkle/robot/wand/brain icons in `frontend/src` or `mobile/src` |
| FR-19 | Partial | 19.1–19.11 built; defects `AUD-015`/`016`/`033`/`047`; `DevEmailSender` only |
| FR-20 | Implemented | Public cover; UI gate (backend gate missing `AUD-016`) |
| FR-21 | Partial | In-app EN/UR docs built; living repo docs heavily drifted (`AUD-041`/`042`) |
| FR-22 | Partial | API-first + API keys (`D59` closed); OpenAPI metadata missing (`AUD-044`); stale `rtm.md` |
| FR-23 | Partial | Threat model + Argon2id/CSRF/gitleaks; gaps `AUD-015`/`016`/`034`/`035`/`037`/`046` |
| FR-24 | Partial | Error shape/fail-closed/local backup; gaps `AUD-001`/`013`/`019`/`036`, no hosted staging/TLS |
| NFR-1 | Pass | 12/12 golden (`pytest -m golden`) |
| NFR-2 | Pass (SQLite) | Mac PG QA `POST /analysis` max `16.80s`, `GET /evidence` conc max `4.95s` |
| NFR-3 | Partial | Legs 1–2 pass; Leg 3 **Blocked (`D60`)**; semantic gap `AUD-032` |
| NFR-4 | Partial | 7/7 runnable faults pass; hosted staging/schedule/monitoring missing (`D63`) |
| NFR-5 | Partial | `D59` closed in code (stale docs); `D62` TLS open; `AUD-015`/`016` |
| NFR-6 | **Blocked (`D61`)** | Kit ready (`user-study-kit/` + `user_study_analysis.py`); no study run |
| NFR-7 | Pass | 96% M3/M4/M5 cov; Compose P0/P1 bugs (`AUD-001`/`019`) |
| NFR-8 | Pass | SEC 10 req/s cap, User-Agent, HTTPS |
| NFR-9 | Partial | Call log works; quota bypassed for M8 (`AUD-002`) |
| NFR-10 | Pass | 23/23 cases (defects `AUD-015`/`033` still found beyond suite) |

## Approved Master-Scope Additions (Absent From Repo — `AUD-053`)
| ID | Requirement | Repo Presence |
|---|---|---|
| **PSX** | Pakistan & US equal first-class markets | **Absent** (`docs/README.md:37-38` explicitly excludes PSX pilot; only `XPAK` MIC alias exists) |
| **FR-25** | Dated financial, corporate, and economic events | **Absent** (narrow SEC-only `OBS-001` exists, labelled "not a ninth risk rule") |
| **FR-26** | Company Exposure Map | **Absent** (0 hits) |
| **FR-27** | Deterministic what-if scenario calculations | **Absent** (0 hits) |
| **FR-28** | Saved research, watchlists, notes, bookmarks, snapshot comparisons | **Absent** (watchlist is device `localStorage` only; Saved screen says "Not available" per `D67`) |
| **FR-29** | Universal country & provider conformance architecture | **Absent** (US hardcoded in `client.ts:401`, `premise.py`, `VAL-012`, macro) |
| **FR-30** | Complete local demo without mandatory paid services | **Conflict** (`demo-script.md:14-19` forbids seeded data; `PRICE_PROVIDER=none`; keys absent) |
| **RS-1** | Separate research experiment (evidence reliability / answerability) | **Absent** (0 hits) |

## Major Doc-vs-Doc Contradictions (`AUD-041`, `AUD-042`, `AUD-052`)
- `rtm.md`, `evaluation-report.md`, `pending-decisions.md` still list **`D59` API keys open** (closed `2026-12-22`, migration `0010`).
- `api.md:122-138` & `deployment.md:154` falsely claim `api_key_*` missing from `config/rate_limits.yaml` and only M11 rate-limited.
- `deployment.md:39,134` falsely claims nginx listens on port `80` (actually `8080`) and `backups/` is not in `.gitignore` (it is, line 48).
- The archived owner checklist and `benchmark-method.md` still quote T6 `50/62` and `9/10` `wrong_period` (superseded by `62/62` and `10/10`).
- `docs/04-specs/contracts.md` omits `report.py`, `export_bundle.py`, `filing_events.py`, `macro.py`.
- `docs/04-specs/evidence.md` marks `Evidence` as `DRAFT`, contradicting `contracts.md` (`Finalized`).
- External `.src/build_srs.py` reported stale (`STATUS.md:41-42`) — would wipe `FR-21..24`, §3.9–3.11 if run.
- `CONTRIBUTING.md:5` specifies direct commits to `main`, contradicting `AGENTS.md:65` PR wording.
