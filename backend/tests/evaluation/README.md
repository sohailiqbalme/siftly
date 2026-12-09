"""M10 evaluation harness: fixed sets, measurements and report evidence (NFR-1–NFR-10).

Every measurement runs against the real backend (seeded SQLite + TestClient)
or the real code, and every number in the evaluation report traces to a test
or a log in this folder. Nothing here calls a real LLM, the internet, or a
real user. A measurement that cannot run is BLOCKED with its reason and
owner — never faked.

Run: `uv run pytest -q -m evaluation` from `backend/`.
"""
