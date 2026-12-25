# Frontend integration boundary
Service: `frontend/src/features/demo195/service.ts` — `DemoService { companies(query), run(id, action) }`.
- demoService: offline synthetic fixtures (fixtures.ts), badged.
- connectedService: throws unavailable, never substitutes demo values.
Replace per surface: implement DemoService against real v1 contract, validate response schema, add contract tests, enable per deployment flag, keep panel unchanged. Backend dependencies by group: Public/Access/Home (auth M11), Markets/Discovery/Company/Evidence (M1-M6 + PSX adapter + price provider decision), Risk/Comparison (M4/M5, D103 active), AI (M7/M8, live model), Personal/Reports/Portfolio (saved-research backend FR-28), Learning (content), Settings (M11), ADM (admin APIs + audit), DEV (diagnostics APIs), SYS (error contracts), FUT (commercial — Scope C, separate approval, billing/broker/API keys). RM-08 untouched: zero backend files changed.
