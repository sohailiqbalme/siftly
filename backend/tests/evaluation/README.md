"""M10 evaluation harness: fixed sets, measurements and report evidence (NFR-1–NFR-10).

Every measurement runs against the real backend (seeded SQLite + TestClient)
or the real code, and every number in the evaluation report traces to a test
or a log in this folder. Nothing here calls a real LLM, the internet, or a
real user. A measurement that cannot run is BLOCKED with its reason and
owner — never faked.

Run: `uv run pytest -q -m evaluation` from `backend/`.

Coverage for NFR-7 (measured separately, never from inside the run that
produces it):
`uv run pytest -q --cov=app.modules.m3_analysis --cov=app.modules.m4_risk --cov=app.modules.m5_peers --cov-report=term-missing`
then per-engine totals from the saved data:
`uv run coverage report --include="app/modules/m3_analysis/*"` (and the
same for m4_risk, m5_peers). Measured 2026-12-09: M3 98%, M4 95%,
M5 98% (combined 97%) — see `docs/05-quality/evaluation-report.md`.
"""
