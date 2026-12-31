# Evidence surface inventory (Phase 03, P03-001–P03-025)

Checked at commit `a4f04f2` plus this change. Status meanings:

- `wired` — the surface exists and every figure/claim group on it has an
  accessible source action (evidence chip/drawer/modal) or an honest
  not-available state in code.
- `not_available` — the surface exists but its data dependency is missing,
  so it renders an explicit not-available state and no figure/claim.
- `interface_only` — a workspace surface definition exists (fields/columns
  only, no data values); it renders honest states until its service is
  connected. No claim is shown, so no source action can exist yet; wiring
  evidence is blocked on that service, not silently assumed.
- `missing` — no surface and no interface definition.

Every path below is checked to exist by
`backend/tests/architecture/test_surface_inventory.py`. Mobile equivalents
are named where they exist; native/device verification remains blocked
(no device evidence in this environment).

| Row | Surface | Status | Evidence wiring / missing dependency | Code |
|---|---|---|---|---|
| P03-001 | landing | wired | Hero figures open the evidence drawer; unavailable figures show not-available | `frontend/src/features/landing/LandingPage.tsx`, `frontend/src/components/EvidenceDrawer.tsx` |
| P03-002 | market | not_available | Index/session/sector/breadth cards are explicit not-available (no licensed market feed; price provider TBD); macro figures carry source status | `frontend/src/features/market/MarketScreen.tsx`, `mobile/src/features/market/MarketScreen.tsx` |
| P03-003 | search | wired | Company results link to the company evidence surfaces; lessons/filings groups are explicit not-available cards | `frontend/src/features/search/SearchScreen.tsx`, `mobile/src/features/search/SearchScreen.tsx` |
| P03-004 | dashboards | interface_only | Workspace `dashboard`/`personalized-feed`/`recent-activity`/`what-changed` definitions only; no dashboard service, no figures shown | `frontend/src/features/shell/workspace/surfaces.ts`, `frontend/src/features/shell/workspace/SurfaceShell.tsx` |
| P03-005 | profiles | wired | Company header figures carry evidence chips with figure-named accessible labels | `frontend/src/features/company/CompanyHeader.tsx`, `frontend/src/components/EvidenceChip.tsx` |
| P03-006 | statements | wired | Financials tab figures show source text and open evidence; filings tab lists filing references | `frontend/src/features/company/CompanyFinancialsTab.tsx`, `frontend/src/features/company/CompanyFilingsTab.tsx` |
| P03-007 | metrics | wired | Key figures/fundamentals open the evidence drawer per metric; unavailable metrics show reason, never a guess | `frontend/src/features/company/CompanyKeyFigures.tsx`, `frontend/src/features/company/CompanyFundamentalsSection.tsx`, `mobile/src/features/analysis/MetricList.tsx` |
| P03-008 | ratios | wired | Same metric evidence path as P03-007 (ratios are metrics MET-003–MET-013/MET-016–MET-019); evidence tab lists every metric with a source button | `frontend/src/features/company/CompanyEvidenceTab.tsx`, `frontend/src/features/company/CompanyEvidenceModal.tsx` |
| P03-009 | valuation | not_available | Fair-value section is not-available today and valuation metrics need a licensed price (provider TBD, raw close withheld); no valuation claim is shown without evidence | `frontend/src/features/company/CompanyFairValueSection.tsx`, `config/methodology_catalogue.yaml` |
| P03-010 | risk | wired | Each finding opens its evidence trace; threshold-distance figures are evidence-backed inputs | `frontend/src/features/company/CompanyRiskSection.tsx`, `frontend/src/features/company/CompanyThresholdDistance.tsx`, `mobile/src/features/analysis/FindingsList.tsx` |
| P03-011 | screeners | interface_only | Workspace `screener`/`advanced-screener`/`saved-screens`/`screener-results` definitions only; no screener service or results | `frontend/src/features/shell/workspace/surfaces.ts` |
| P03-012 | peers | wired | Peer median/range table with not-available cells; no ranking; peer figures trace to the company evidence path | `frontend/src/features/peers/PeersScreen.tsx`, `frontend/src/features/company/CompanyPeersTab.tsx`, `mobile/src/features/peers/PeersScreen.tsx` |
| P03-013 | charts | wired | Chart has a data table naming every point (web) and per-point accessible labels (mobile); empty series is not-available, never an invented line | `frontend/src/features/company/CompanyChartSection.tsx`, `mobile/src/features/analysis/TrendChart.tsx` |
| P03-014 | portfolio | interface_only | Workspace `portfolio`/`holdings`/`transactions`/`allocation` definitions only; no portfolio service, no holdings or advice | `frontend/src/features/shell/workspace/surfaces.ts` |
| P03-015 | watchlists | interface_only | Workspace `bookmarks` definition and market watchlist not-available card; no watchlist service | `frontend/src/features/shell/workspace/surfaces.ts`, `frontend/src/features/market/MarketScreen.tsx` |
| P03-016 | news | interface_only | Workspace `news-announcements` definition only; no licensed news provider, nothing scraped, no headlines shown | `frontend/src/features/shell/workspace/surfaces.ts` |
| P03-017 | events | wired | Filing-event observations carry form/date/accession and a deterministic SEC Archives link; empty result names the checked range | `frontend/src/features/company/CompanyFilingEventsSection.tsx`, `backend/app/core/evidence_links.py` |
| P03-018 | exposures | interface_only | Workspace `exposure-map`/`sector-exposure`/`currency-exposure` definitions only; no exposure service or figures | `frontend/src/features/shell/workspace/surfaces.ts` |
| P03-019 | scenarios | interface_only | Workspace `scenario-calculator`/`scenario-results` definitions only; no scenario calculation in backend/config (see DERIVED-SCENARIOS) | `frontend/src/features/shell/workspace/surfaces.ts`, `config/methodology_catalogue.yaml` |
| P03-020 | education | wired | Learn/docs explain formulas with the versioned catalogue references; illustrative examples are labelled, not real-company claims | `frontend/src/features/learn/LearnScreen.tsx`, `frontend/src/features/docs/DocsScreen.tsx`, `docs/methodology/formula-catalogue.md` |
| P03-021 | saved research | wired | Saved snapshots are immutable; export carries figures with formula/inputs/provenance (JSON/CSV bundle) | `frontend/src/features/saved/SavedScreen.tsx`, `mobile/src/features/saved/SavedScreen.tsx`, `backend/app/contracts/export_bundle.py` |
| P03-022 | alerts | interface_only | Workspace `alerts`/`notifications`/`notification-settings` definitions only; no alert service, nothing sent | `frontend/src/features/shell/workspace/surfaces.ts` |
| P03-023 | chat | wired | Assistant citations open the evidence drawer; unsupported claims are blocked by the verifier, answers carry no internal codes | `frontend/src/features/assistant/AssistantChatScreen.tsx`, `frontend/src/features/assistant/AssistantAnswerBlock.tsx`, `mobile/src/features/assistant/AssistantScreen.tsx` |
| P03-024 | voice transcripts | wired | Transcript is shown for review before use; speech errors are localised plain messages; no transcript claim bypasses evidence | `frontend/src/features/assistant/useVoiceInput.ts`, `mobile/src/features/assistant/VoicePanel.tsx` |
| P03-025 | reports | wired | Report/export bundle carries per-figure evidence; print/PDF path is the company report, workbook hyperlink behaviour is unverified | `mobile/src/features/evidence/ReportScreen.tsx`, `backend/app/modules/m6_evidence/domain/export_csv.py`, `docs/evidence/link-audit-2026-12-31.md` |
