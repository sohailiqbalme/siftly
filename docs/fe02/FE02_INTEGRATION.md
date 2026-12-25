# FE-02 integration — real operations

Backend inventory + live disposable run: ../fe02-evidence-backend.md
(43 paths / 50 operations; auth proven end-to-end on temp SQLite;
health/sources/macro/search degradation observed; server killed, DB deleted).

Connected reads: health/source status, macro (US + honest PK unsupported),
company candidates/search (503 bilingual degradation when provider down),
company report/statements/metrics/trends/risk, peers, filing events,
figure evidence, assistant history, admin user list (role-gated).
Connected writes: register/login/logout, profile, password change/reset,
email verify, account delete, admin disable, assistant ask, voice
transcribe, evidence-bundle download, company ingest by ticker.
Client-only: landing/about/legal/learn copy, onboarding/experience/language/
theme preferences, device-local watchlist (labelled, not synced).
Absent contracts (honest unavailable, no substitute): saved analyses,
watchlist sync, bookmarks, notes, alerts, notifications, portfolio,
reports builder, screener, indices/sectors/heatmap/movers, dividends,
news, governance, ownership/insiders/analyst, document viewer/chat,
exposure/scenario, admin workspaces beyond users, developer workspaces,
all commercial surfaces. Price metrics blocked on provider decision.
