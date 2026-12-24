# Financial Validation Policy

How financial correctness is established and kept. Evidence:
`../remediation/RM_06_FINANCIAL_CORRECTNESS.md`,
`../remediation/RM_07_RISK_AND_PEER_ANALYSIS.md`,
`../remediation/artifacts/financial_formula_verification.json`,
`risk_rule_verification.json`, `peer_comparison_verification.json`,
`../validation/` (golden policy/audit).

1. **Independent expected values:** golden fixtures are calculated by an
   independent calculator (`backend/tests/golden/m3_golden_calc.py`) that
   shares no production formula code; expected values are never generated
   by the engine they test and never edited merely to pass (owner gate).
2. **Edge matrix:** every metric/rule is tested at sign/zero boundaries —
   negative/zero denominators, loss numerators, tax rate outside [0,1],
   prior-loss growth, negative equity, zero interest, boundary equality
   (passes; RULE-005 exact-N fires), missing inputs, gaps, duration
   mismatches, cumulative-vs-standalone derivation, sector exclusion.
3. **State honesty:** triggered / not triggered / insufficient_data /
   not_applicable / not_configured / error are distinct and tested;
   insufficient evidence never renders as safety or as a numeric zero.
4. **Versioning:** formula version (`config/metrics.yaml`), threshold
   version, sector-map version and peer-policy version are recorded on
   results/findings/snapshots; changes bump versions and re-run golden +
   rule + benchmark suites; historical snapshots are never silently
   recomputed under new assumptions.
5. **Threshold validation:** D103 values are project-defined screening
   parameters justified by documented benchmark ranges and false-positive/
   negative analysis — not tuned against the golden companies and not
   optimized for benchmark score. Sensitivity/sector-table work, if done,
   uses data separate from final evaluation data.
6. **Data validation (FR-3):** completeness, duplicates, scale/unit,
   internal consistency (VAL rules), staleness and fiscal-year warnings;
   seeded invalid-record detection is measured on seeded sets only and
   reported as such.
7. **Claim verification:** assistant numbers are checked against evidence
   (value, metric, period, duration, currency, unit, scale, sign);
   unsupported claims block or fall back deterministically; benchmark is
   reproducible byte-identically with provider isolation.
8. **Unverified stays unverified:** PostgreSQL 18 execution, live provider
   payloads, native-device behaviour and human benchmark sign-off are
   reported as open until actually run/signed. Skipped tests are not
   passed tests.
