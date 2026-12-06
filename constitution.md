# Project Constitution

These principles guide every decision. A change here needs team approval and an ADR.

1. **Evidence first.** No number without a traceable source and calculation.
2. **Deterministic core.** Data, metrics, risk rules and peer analysis are plain code, not model guesses.
3. **The LLM explains; it does not decide.** It only explains validated results, and a verifier checks it.
4. **Honest limits.** Educational tool. No advice, no prediction. Show limits and data gaps clearly.
5. **Traceability.** Every objective links to requirements, code and tests (see the RTM).
6. **Small, safe changes.** Spec before code. Tests with every change. `make check` before every merge.
7. **Reproducible.** Same input gives the same output. Versions are pinned. Setup is one command.
8. **Respect data rules.** Follow source terms, licences and rate limits. Protect secrets.
   SEC gives filings, not prices. Yahoo is rejected. Price provider is TBD; Tiingo is backup only.
9. **Clear for everyone.** Simple English in docs. Decisions are written in the decision log.
10. **Accounts are part of the system.** Login protects saved work and history. Auth is secure by design.
11. **One system, two screens.** Web and mobile share one backend and one set of verified results.
12. **Modular and fault-isolated.** Each module stands on its own with one public interface.
    If one module is empty, broken or missing, the rest of the system still works and still
    produces results. A module fails on its own part only, never for the whole system.
13. **Universal, not hard-coded.** Every market enters through a data adapter. Thresholds,
    weights and model names live in config files, never in code.
14. **Production-ready, not a side project.** The system is built completely, to industry
    standard, so nothing has to be done or redone afterwards.
