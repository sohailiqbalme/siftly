---
id: DOC-RTM
title: Requirements Traceability Matrix
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-09
---

# Requirements Traceability Matrix

| Objective | Requirement | Module | Spec | Code | Test | Status |
|---|---|---|---|---|---|---|
| O2 | FR-1 | M1 | specs/m1-acquisition/ | backend/app/modules/m1_acquisition/ | test_m1_unit.py, test_m1_acquisition_flow.py | implemented (offline-verified; real provider TBD) |
| O2 | FR-2 | M1 | specs/m1-acquisition/ | backend/app/modules/m1_acquisition/adapters/, config/companies.yaml | test_m1_unit.py, test_m1_acquisition_flow.py | implemented (EDGAR ready; price provider TBD via FakeMarketDataSource) |
| O2 | FR-3 | M2 | specs/m2-validation/, docs/04-specs/validation.md | backend/app/contracts/, backend/app/modules/m2_validation/, backend/app/modules/m1_acquisition/domain/data_quality.py, backend/alembic/versions/0002_m2_canonical_model.py, backend/alembic/versions/0003_m2_validation_outcomes.py | test_contracts.py, test_m2_schema_and_migrations.py, test_validation_rules.py, test_m2_validation_flow.py, test_m1_unit.py, test_m1_acquisition_flow.py | implemented (15 rules across 3 tiers + D1 outcomes + 100% seeded invalid detection verified; open threshold items TODO(supervisor)) |
| O3 | FR-4 | M3 | specs/m3-analysis/, docs/04-specs/metrics.md | backend/app/modules/m3_analysis/, backend/app/contracts/metrics.py, config/metrics.yaml | test_growth.py, test_profitability.py, test_liquidity.py, test_leverage.py, test_cash_flow.py, test_efficiency.py, test_valuation.py, test_named_models.py, test_engine.py, test_trends.py, test_m3_analysis_flow.py, test_invariants.py, test_m3_golden.py | implemented (26 formulas + trends + 3 endpoints; 10-company golden tests 11 passed; open items TODO(supervisor)) |
| O4 | FR-5 | M4 | specs/m4-risk/, docs/04-specs/risk.md | backend/app/modules/m4_risk/, backend/app/contracts/risk.py, config/risk_rules.yaml | test_thresholds.py, test_registry.py, test_inputs.py, test_outcome.py, test_rule_001_liquidity.py, test_rule_002_profitability.py, test_rule_003_leverage.py, test_rule_004_free_cash_flow.py, test_rule_005_margin_pressure.py, test_rule_006_profit_cash_divergence.py, test_rule_007_sales_cash_divergence.py, test_rule_008_data_quality.py, test_engine.py, test_m4_risk_flow.py, test_invariants.py | implemented (8 rules + engine + 3 endpoints; all thresholds null TODO(supervisor)) |
| O4 | FR-6 | M4 | specs/m4-risk/, docs/04-specs/risk.md | backend/app/modules/m4_risk/domain/thresholds.py, config/risk_rules.yaml | test_thresholds.py, test_m4_risk_flow.py | implemented (thresholds from config at run time, version recorded in every finding; all values null TODO(supervisor)) |
| O5 | FR-7 | M5 | specs/m5-peers/ | backend/app/modules/m5_peers/ | test_median.py, test_comparison.py, test_outcome.py, test_m5_peers_flow.py, test_invariants.py | implemented (sector suggestion + caller-supplied peers; open item TODO(supervisor)) |
| O5 | FR-8 | M5 | specs/m5-peers/ | backend/app/modules/m5_peers/, backend/app/contracts/peers.py | test_median.py, test_comparison.py, test_outcome.py, test_m5_peers_flow.py, test_invariants.py | implemented (median + range only, never ranking; minimum 3 peers, previous-available period matching, date flags; open items TODO(supervisor)) |
| O6 | FR-9 | M6 | specs/m6-evidence/, docs/04-specs/report.md | backend/app/modules/m6_evidence/, backend/app/contracts/report.py, backend/app/contracts/evidence.py, backend/alembic/versions/0004_m6_reports.py | test_report_contract.py, test_figure_ids.py, test_chart_series.py, test_provenance.py, test_evidence_view.py, test_report_builder.py, test_m6_evidence_flow.py, test_invariants.py, test_m2_schema_and_migrations.py | implemented (provenance completeness check + immutable report snapshots + evidence view per figure; open items TODO(supervisor)) |
| O6 | FR-10 | M6 | specs/m6-evidence/, docs/04-specs/report.md | backend/app/modules/m6_evidence/, backend/app/contracts/report.py, backend/alembic/versions/0004_m6_reports.py | test_report_contract.py, test_report_builder.py, test_chart_series.py, test_m6_evidence_flow.py, test_invariants.py | implemented (structured report: metrics + trends, findings, peer comparison, data-quality info, tables + chart-ready series; no charting library picked, B8 open) |
| O7 | FR-11 | M7 | specs/m7-explain-verify/, docs/04-specs/explanation.md | backend/app/modules/m7_explain_verify/, backend/app/contracts/assistant.py | test_contracts.py, test_verifier.py, test_fake_adapter.py, test_fallback.py, test_scope_guard.py, test_api.py, test_m7_explain_verify_flow.py, test_invariants.py | implemented (verifier + fake adapter + deterministic fallback + scope guard + notice key; M7 invariant un-skipped and passing; open items TODO(supervisor)) |
| O7 | FR-12 | M8 | specs/m8-assistant/ | — | — | proposed |
| O7 | FR-13 | M8 | specs/m8-assistant/ | backend/app/modules/m7_explain_verify/ (scope guard, consumed by M8 in Step 10) | test_scope_guard.py, test_api.py, test_m7_explain_verify_flow.py | guard implemented in M7 (decline + what the system can answer); assistant wiring is Step 10 |
| O8 | FR-14 | M9 | specs/m9-interface/ | backend/app/contracts/assistant.py (`notice_key`), packages/i18n/src/en.json, packages/i18n/src/ur.json (`app.educationalNotice`) | test_contracts.py, test_scope_guard.py | notice owned as a shared translatable string in M7; screen rendering is Step 11 |
| O8 | FR-15 | M9 | specs/m9-interface/ | — | — | proposed |
| O7 | FR-16 | M8 | specs/m8-assistant/ | — | — | proposed |
| O8 | FR-17 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-18 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-19 | M11 | specs/m11-accounts/ | backend/app/modules/m11_accounts/, frontend/src/features/auth/ | test_auth_unit.py, test_m11_auth_flow.py, test_m11_security_nfr10.py, test_invariants.py, AuthWorkspace.test.tsx | implemented (provisional numbers TODO(supervisor)) |
| O8 | FR-20 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-21 | M9 | specs/m9-interface/ | — | — | proposed |
| O8 | FR-22 | M1–M11 | specs/ (per module) | — | — | proposed |
| O8 | FR-23 | M1–M11 (cross-cutting) | docs/05-quality/security-privacy.md | — | — | proposed |
| O8 | FR-24 | M1–M11 (cross-cutting) | docs/02-architecture/ + docs/07-delivery/deployment.md | — | — | proposed |
