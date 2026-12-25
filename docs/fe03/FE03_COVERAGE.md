# FE-03 coverage

Frontend complete: **195/195**. Groups: {'revalidated': 90, 'partial-gap': 21, 'missing-layout': 82, 'replacement': 2}. Integration: {'FULL': 55, 'CLIENT_ONLY': 35, 'BLOCKED_CONTRACT': 102, 'BLOCKED_DATA': 3}.
Interface-complete does not mean service-connected; blocked rows name the exact dependency.

| ID | Surface | Group | Frontend | Integration | Entry | Dependency |
|---|---|---|---|---|---|---|
| 01 | Landing | revalidated | COMPLETE | FULL | #/ landing + search | none for current scope |
| 02 | Features | revalidated | COMPLETE | CLIENT_ONLY | #/ landing, #/about, #/docs | none for current scope |
| 03 | How it works | revalidated | COMPLETE | CLIENT_ONLY | #/ landing, #/about, #/docs | none for current scope |
| 04 | About | revalidated | COMPLETE | CLIENT_ONLY | #/ landing, #/about, #/docs | none for current scope |
| 05 | Sources and methodology | revalidated | COMPLETE | FULL | #/sources | none for current scope |
| 06 | FAQ | revalidated | COMPLETE | CLIENT_ONLY | #/ landing, #/about, #/docs | none for current scope |
| 07 | Contact and support | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/contact-support | No support-ticket/contact submission contract; no fake confirmation shown |
| 08 | Privacy | revalidated | COMPLETE | CLIENT_ONLY | #/legal/privacy, #/legal/terms, #/legal/disclosures | none for current scope |
| 09 | Terms and disclosures | revalidated | COMPLETE | CLIENT_ONLY | #/legal/privacy, #/legal/terms, #/legal/disclosures | none for current scope |
| 10 | Sign in | revalidated | COMPLETE | FULL | #/login #/register #/verify-email #/forgot-password #/reset-password | none for current scope |
| 11 | Registration | revalidated | COMPLETE | FULL | #/login #/register #/verify-email #/forgot-password #/reset-password | none for current scope |
| 12 | Email verification | revalidated | COMPLETE | FULL | #/login #/register #/verify-email #/forgot-password #/reset-password | none for current scope |
| 13 | Forgot password | revalidated | COMPLETE | FULL | #/login #/register #/verify-email #/forgot-password #/reset-password | none for current scope |
| 14 | Reset password | revalidated | COMPLETE | FULL | #/login #/register #/verify-email #/forgot-password #/reset-password | none for current scope |
| 15 | Onboarding | revalidated | COMPLETE | CLIENT_ONLY | #/onboarding, #/learn, settings | none for current scope |
| 16 | Knowledge assessment | revalidated | COMPLETE | CLIENT_ONLY | #/onboarding, #/learn, settings | none for current scope |
| 17 | Market and language setup | revalidated | COMPLETE | CLIENT_ONLY | #/onboarding, #/learn, settings | none for current scope |
| 18 | Experience selection | revalidated | COMPLETE | CLIENT_ONLY | #/onboarding, #/learn, settings | none for current scope |
| 19 | Dashboard | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/dashboard | No saved-research/activity/feed/notification contract (saved analyses endpoint a |
| 20 | Personalized feed | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/personalized-feed | No saved-research/activity/feed/notification contract (saved analyses endpoint a |
| 21 | Recent activity | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/recent-activity | No saved-research/activity/feed/notification contract (saved analyses endpoint a |
| 22 | What changed | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/what-changed | No saved-research/activity/feed/notification contract (saved analyses endpoint a |
| 23 | Notifications | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/notifications | No saved-research/activity/feed/notification contract (saved analyses endpoint a |
| 24 | Global overview | revalidated | COMPLETE | FULL | #/market | none for current scope |
| 25 | PSX overview | partial-gap | COMPLETE | BLOCKED_DATA | #/workspace/psx-overview | PSX market data permission/cohort pending; US data never relabelled |
| 26 | US overview | revalidated | COMPLETE | FULL | #/market | none for current scope |
| 27 | Indices | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/indices | No indices/sectors/heatmap/movers/calendar contract |
| 28 | Index details | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/index-details | No indices/sectors/heatmap/movers/calendar contract |
| 29 | Sector overview | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/sector-overview | No indices/sectors/heatmap/movers/calendar contract |
| 30 | Sector analysis | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/sector-analysis | No indices/sectors/heatmap/movers/calendar contract |
| 31 | Market heatmap | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/market-heatmap | No indices/sectors/heatmap/movers/calendar contract |
| 32 | Movers | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/movers | No indices/sectors/heatmap/movers/calendar contract |
| 33 | Most active | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/most-active | No indices/sectors/heatmap/movers/calendar contract |
| 34 | Market calendar | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/market-calendar | No indices/sectors/heatmap/movers/calendar contract |
| 35 | Global search | revalidated | COMPLETE | FULL | #/search, #/companies | none for current scope |
| 36 | Company directory | revalidated | COMPLETE | FULL | #/search, #/companies | none for current scope |
| 37 | Screener | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/screener | No screener/saved-screen/Shariah/dividend-discovery contract |
| 38 | Advanced screener | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/advanced-screener | No screener/saved-screen/Shariah/dividend-discovery contract |
| 39 | Saved screens | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/saved-screens | No screener/saved-screen/Shariah/dividend-discovery contract |
| 40 | Results | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/screener-results | No screener/saved-screen/Shariah/dividend-discovery contract |
| 41 | Shariah screen | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/shariah-screen | No screener/saved-screen/Shariah/dividend-discovery contract |
| 42 | Dividend discovery | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/dividend-discovery | No screener/saved-screen/Shariah/dividend-discovery contract |
| 43 | Company overview | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 44 | Profile | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 45 | Income statement | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 46 | Balance sheet | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 47 | Cash flow | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 48 | Ratios | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 49 | Profitability | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 50 | Growth | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 51 | Liquidity and solvency | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 52 | Efficiency | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 53 | Historical trends | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 54 | Valuation | partial-gap | COMPLETE | BLOCKED_DATA | #/workspace/valuation | Price provider not selected (owner/supervisor decision); metrics show not availa |
| 55 | Dividend analysis | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/dividend-analysis | No dividend/news/governance/ownership (13F/Form 4) contract |
| 56 | Financial health | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 57 | Company risk | revalidated | COMPLETE | FULL | #/company/<TICKER> tabs | none for current scope |
| 58 | Price and volume | partial-gap | COMPLETE | BLOCKED_DATA | #/workspace/price-volume | Price provider not selected (owner/supervisor decision); metrics show not availa |
| 59 | News and announcements | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/news-announcements | No dividend/news/governance/ownership (13F/Form 4) contract |
| 60 | Filings | revalidated | COMPLETE | FULL | #/company filings/events | none for current scope |
| 61 | Governance | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/governance | No dividend/news/governance/ownership (13F/Form 4) contract |
| 62 | Ownership | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/ownership | No dividend/news/governance/ownership (13F/Form 4) contract |
| 63 | Research summary | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/research-summary | No saved-research draft persistence contract |
| 64 | Evidence inspection | revalidated | COMPLETE | FULL | evidence trace from any figure | none for current scope |
| 65 | Document viewer | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/document-viewer | No document-viewer/page-highlight contract |
| 66 | Calculation inspector | revalidated | COMPLETE | FULL | evidence trace from any figure | none for current scope |
| 67 | Provenance | revalidated | COMPLETE | FULL | evidence trace from any figure | none for current scope |
| 68 | Conflict resolution | revalidated | COMPLETE | FULL | assistant/verifier conflict state | none for current scope |
| 69 | Missing and stale data | revalidated | COMPLETE | FULL | evidence trace from any figure | none for current scope |
| 70 | Quality and coverage | revalidated | COMPLETE | FULL | evidence trace from any figure | none for current scope |
| 71 | Historical snapshots | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/historical-snapshots | No saved snapshot list/restore contract |
| 72 | Claim verification | revalidated | COMPLETE | FULL | evidence trace from any figure | none for current scope |
| 73 | Macro dashboard | revalidated | COMPLETE | FULL | #/market macro | none for current scope |
| 74 | Economic indicator | revalidated | COMPLETE | FULL | #/market macro | none for current scope |
| 75 | Event timeline | revalidated | COMPLETE | FULL | #/company filing events | none for current scope |
| 76 | Exposure map | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/exposure-map | Exposure/scenario services are future scope; no client-side simulation |
| 77 | Sector exposure | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/sector-exposure | Exposure/scenario services are future scope; no client-side simulation |
| 78 | Interest sensitivity | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/interest-sensitivity | Exposure/scenario services are future scope; no client-side simulation |
| 79 | Currency exposure | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/currency-exposure | Exposure/scenario services are future scope; no client-side simulation |
| 80 | Commodity exposure | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/commodity-exposure | Exposure/scenario services are future scope; no client-side simulation |
| 81 | Policy developments | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/policy-developments | Exposure/scenario services are future scope; no client-side simulation |
| 82 | Market move explainer | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/market-move-explainer | Exposure/scenario services are future scope; no client-side simulation |
| 83 | Scenario calculator | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/scenario-calculator | Exposure/scenario services are future scope; no client-side simulation |
| 84 | Scenario results | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/scenario-results | Exposure/scenario services are future scope; no client-side simulation |
| 85 | Company comparison | revalidated | COMPLETE | FULL | #/peers, company peers | none for current scope |
| 86 | Industry peers | revalidated | COMPLETE | FULL | #/peers, company peers | none for current scope |
| 87 | Metric comparison | revalidated | COMPLETE | FULL | #/peers, company peers | none for current scope |
| 88 | Risk comparison | revalidated | COMPLETE | FULL | #/company risk + peers | none for current scope |
| 89 | Saved comparisons | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/saved-comparisons | No saved-comparison persistence contract |
| 90 | Assistant | revalidated | COMPLETE | FULL | #/assistant | none for current scope |
| 91 | Conversation history | revalidated | COMPLETE | FULL | #/assistant | none for current scope |
| 92 | Company chat | revalidated | COMPLETE | FULL | #/assistant | none for current scope |
| 93 | Document chat | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/document-chat | No document-chat/excerpt contract |
| 94 | Answer verification | revalidated | COMPLETE | FULL | #/assistant | none for current scope |
| 95 | Conflicting answer | revalidated | COMPLETE | FULL | #/assistant | none for current scope |
| 96 | Abstention | revalidated | COMPLETE | FULL | #/assistant | none for current scope |
| 97 | Voice | revalidated | COMPLETE | FULL | #/assistant | none for current scope |
| 98 | Urdu explanations | revalidated | COMPLETE | FULL | #/assistant | none for current scope |
| 99 | Watchlists | revalidated | COMPLETE | CLIENT_ONLY | sidebar watchlist (device-local) | none for current scope |
| 100 | Watchlist detail | revalidated | COMPLETE | CLIENT_ONLY | sidebar watchlist (device-local) | none for current scope |
| 101 | Bookmarks | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/bookmarks | No bookmarks/notes/snapshots/alerts contract |
| 102 | Notes | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/notes | No bookmarks/notes/snapshots/alerts contract |
| 103 | Saved snapshots | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/saved-snapshots | No bookmarks/notes/snapshots/alerts contract |
| 104 | Change history | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/change-history | No bookmarks/notes/snapshots/alerts contract |
| 105 | Alerts | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/alerts | No bookmarks/notes/snapshots/alerts contract |
| 106 | Reports dashboard | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/reports | No report builder/saved-report contract |
| 107 | Report builder | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/report-builder | No report builder/saved-report contract |
| 108 | Report customization | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/report-customization | No report builder/saved-report contract |
| 109 | Preview | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/report-preview | No report builder/saved-report contract |
| 110 | Saved reports | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/saved-reports | No report builder/saved-report contract |
| 111 | Report evidence | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/report-evidence | No report builder/saved-report contract |
| 112 | Downloads | revalidated | COMPLETE | FULL | evidence bundle download | none for current scope |
| 113 | Portfolio dashboard | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/portfolio | No educational-portfolio contract; no seeded holdings |
| 114 | Holdings | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/holdings | No educational-portfolio contract; no seeded holdings |
| 115 | Transactions | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/transactions | No educational-portfolio contract; no seeded holdings |
| 116 | Performance | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/portfolio-performance | No educational-portfolio contract; no seeded holdings |
| 117 | Allocation | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/allocation | No educational-portfolio contract; no seeded holdings |
| 118 | Portfolio risk | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/portfolio-risk | No educational-portfolio contract; no seeded holdings |
| 119 | Learning dashboard | revalidated | COMPLETE | CLIENT_ONLY | #/learn | none for current scope |
| 120 | Glossary | revalidated | COMPLETE | CLIENT_ONLY | #/learn | none for current scope |
| 121 | Ratio lessons | revalidated | COMPLETE | CLIENT_ONLY | #/learn | none for current scope |
| 122 | Statement tutorial | revalidated | COMPLETE | CLIENT_ONLY | #/learn | none for current scope |
| 123 | Risk fundamentals | revalidated | COMPLETE | CLIENT_ONLY | #/learn | none for current scope |
| 124 | Interactive exercises | revalidated | COMPLETE | CLIENT_ONLY | #/learn | none for current scope |
| 125 | Profile | revalidated | COMPLETE | FULL | #/account, #/settings | none for current scope |
| 126 | Account and security | revalidated | COMPLETE | FULL | #/account, #/settings | none for current scope |
| 127 | Appearance and accessibility | revalidated | COMPLETE | CLIENT_ONLY | #/settings | none for current scope |
| 128 | Language and market | revalidated | COMPLETE | CLIENT_ONLY | #/settings | none for current scope |
| 129 | Notification settings | partial-gap | COMPLETE | BLOCKED_CONTRACT | #/workspace/notification-settings | No notification-preferences contract |
| 130 | Privacy controls | revalidated | COMPLETE | FULL | #/account, #/settings | none for current scope |
| ADM-01 | Admin dashboard | revalidated | COMPLETE | FULL | #/admin (admin role only) | none for current scope |
| ADM-02 | Users | revalidated | COMPLETE | FULL | #/admin (admin role only) | none for current scope |
| ADM-03 | Roles | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-roles | No admin contract for this workspace |
| ADM-04 | Companies | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-companies | No admin contract for this workspace |
| ADM-05 | Markets | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-markets | No admin contract for this workspace |
| ADM-06 | Providers | revalidated | COMPLETE | FULL | #/sources + health | none for current scope |
| ADM-07 | Documents | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-documents | No admin contract for this workspace |
| ADM-08 | Review queue | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-review-queue | No admin contract for this workspace |
| ADM-09 | Reconciliation | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-reconciliation | No admin contract for this workspace |
| ADM-10 | Events | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-events | No admin contract for this workspace |
| ADM-11 | Exposures | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-exposures | No admin contract for this workspace |
| ADM-12 | Knowledge base | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-knowledge-base | No admin contract for this workspace |
| ADM-13 | Audit log | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-audit-log | No admin contract for this workspace |
| ADM-14 | System settings | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-system-settings | No admin contract for this workspace |
| ADM-15 | Backup and recovery | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/admin-backup-recovery | No admin contract for this workspace |
| DEV-01 | System health | revalidated | COMPLETE | FULL | #/sources health status | none for current scope |
| DEV-02 | Data explorer | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-data-explorer | No authorized developer/QA read contract; internal records stay out of product |
| DEV-03 | API console | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-api-console | No authorized developer/QA read contract; internal records stay out of product |
| DEV-04 | Provider monitor | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-provider-monitor | No authorized developer/QA read contract; internal records stay out of product |
| DEV-05 | Ingestion monitor | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-ingestion-monitor | No authorized developer/QA read contract; internal records stay out of product |
| DEV-06 | Extraction inspector | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-extraction-inspector | No authorized developer/QA read contract; internal records stay out of product |
| DEV-07 | Normalization inspector | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-normalization-inspector | No authorized developer/QA read contract; internal records stay out of product |
| DEV-08 | Calculation tester | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-calculation-tester | No authorized developer/QA read contract; internal records stay out of product |
| DEV-09 | Risk tester | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-risk-tester | No authorized developer/QA read contract; internal records stay out of product |
| DEV-10 | Peer tester | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-peer-tester | No authorized developer/QA read contract; internal records stay out of product |
| DEV-11 | Evidence pipeline | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-evidence-pipeline | No authorized developer/QA read contract; internal records stay out of product |
| DEV-12 | Snapshot inspector | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-snapshot-inspector | No authorized developer/QA read contract; internal records stay out of product |
| DEV-13 | Retrieval inspector | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-retrieval-inspector | No authorized developer/QA read contract; internal records stay out of product |
| DEV-14 | Decision gate | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-decision-gate | No authorized developer/QA read contract; internal records stay out of product |
| DEV-15 | Claim verifier | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-claim-verifier | No authorized developer/QA read contract; internal records stay out of product |
| DEV-16 | Scenario tester | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-scenario-tester | No authorized developer/QA read contract; internal records stay out of product |
| DEV-17 | Benchmarks | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-benchmarks | No authorized developer/QA read contract; internal records stay out of product |
| DEV-18 | Automated tests | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-automated-tests | No authorized developer/QA read contract; internal records stay out of product |
| DEV-19 | Application logs | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/ops-application-logs | No authorized developer/QA read contract; internal records stay out of product |
| DEV-20 | Roadmap tracker | replacement | COMPLETE | BLOCKED_CONTRACT | #/workspace/release-checks | Demonstration retired in FE-02; regression test in shell.test.tsx |
| SYS-01 | Loading | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-02 | Empty | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-03 | Insufficient evidence | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-04 | Conflicting evidence | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-05 | Outdated information | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-06 | Unsupported company | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-07 | Unsupported market | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-08 | Offline | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-09 | Connection error | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-10 | Expired session | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-11 | Access denied | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-12 | Page missing | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-13 | Internal error | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-14 | Maintenance | revalidated | COMPLETE | CLIENT_ONLY | shared states in production views | none for current scope |
| SYS-15 | Offline demonstration | replacement | COMPLETE | BLOCKED_CONTRACT | #/workspace/offline-recovery | Demonstration retired in FE-02; regression test in shell.test.tsx |
| FUT-01 | Pricing | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/pricing | Commercial scope separate; no approved published contract/pricing |
| FUT-02 | Billing | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/billing | Commercial scope separate; no approved published contract/pricing |
| FUT-03 | Broker partnership | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/broker-partnership | Commercial scope separate; no approved published contract/pricing |
| FUT-04 | Institutional dashboard | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/institutional-dashboard | Commercial scope separate; no approved published contract/pricing |
| FUT-05 | Organization management | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/organization-management | Commercial scope separate; no approved published contract/pricing |
| FUT-06 | Team research | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/team-research | Commercial scope separate; no approved published contract/pricing |
| FUT-07 | Shared reports | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/shared-reports | Commercial scope separate; no approved published contract/pricing |
| FUT-08 | White label | revalidated | COMPLETE | CLIENT_ONLY | #/settings appearance | none for current scope |
| FUT-09 | API documentation | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/api-documentation | Commercial scope separate; no approved published contract/pricing |
| FUT-10 | API key management | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/api-keys | API-key backend exists; no authorized frontend key-management surface approved y |
| FUT-11 | Data licensing | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/data-licensing | Commercial scope separate; no approved published contract/pricing |
| FUT-12 | International markets | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/international-markets | Commercial scope separate; no approved published contract/pricing |
| FUT-13 | Advanced portfolio | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/advanced-portfolio | Commercial scope separate; no approved published contract/pricing |
| FUT-14 | Collaborative research | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/collaborative-research | Commercial scope separate; no approved published contract/pricing |
| FUT-15 | Enterprise usage | missing-layout | COMPLETE | BLOCKED_CONTRACT | #/workspace/enterprise-usage | Commercial scope separate; no approved published contract/pricing |
