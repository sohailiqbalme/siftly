# Golden tests

A golden test checks a calculation against a value worked out by hand.

## How to add one

1. Pick a real company. Calculate the answer **by hand** from its official filing.
2. Store the input data in `backend/tests/fixtures/` (for example
   `fixtures/aapl-2024-income-statement.json`).
3. Store the expected result next to it (for example
   `fixtures/aapl-2024-expected.json`).
4. Write the test in `backend/tests/golden/` with the marker `@pytest.mark.golden`.
5. Say which tolerance is allowed (for example: values must match to 2 decimal places).
   Write the tolerance in the test, not in a comment somewhere else.

## Rules

- Expected files change only with an approved reason. If a value changes, say why.
- A golden test never calls the internet or a real LLM.
- Run golden tests alone with `make test-golden`.
- Expected values were worked out with the independent calculator in this
  directory (`m3_golden_calc.py`, pure Decimal arithmetic from
  `docs/04-specs/formulas.md`, never the engine). Verify stored expected
  values against it with `python3 backend/tests/golden/m3_golden_calc.py
  --check backend/tests/fixtures/m3_golden/<ticker>.json`.
