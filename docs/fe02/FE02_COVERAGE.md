# FE-02 coverage — all 195 surfaces

Denominator: 195. Counts: {'VERIFIED_CONNECTED': 55, 'VERIFIED_CLIENT': 21, 'BLOCKED_CONTRACT': 100, 'BLOCKED_DATA': 3, 'SUPERSEDED': 2, 'VERIFIED_STATE': 14}

| ID | Surface | Disposition | Production route/state | Operation / dependency |
|---|---|---|---|---|
| 01 | Landing | VERIFIED_CONNECTED | #/ landing + search | GET search/companies via api/client.ts searchCompaniesV3 |
| 02 | Features | VERIFIED_CLIENT | #/ landing, #/about, #/docs | Static approved copy; feature links resolve to production views |
| 03 | How it works | VERIFIED_CLIENT | #/ landing, #/about, #/docs | Static approved copy; feature links resolve to production views |
| 04 | About | VERIFIED_CLIENT | #/ landing, #/about, #/docs | Static approved copy; feature links resolve to production views |
| 05 | Sources and methodology | VERIFIED_CONNECTED | #/sources | GET /api/v1/health source config + sources view |
| 06 | FAQ | VERIFIED_CLIENT | #/ landing, #/about, #/docs | Static approved copy; feature links resolve to production views |
| 07 | Contact and support | BLOCKED_CONTRACT | no public entry point | No support-ticket/contact submission contract; no fake confirmation shown |
| 08 | Privacy | VERIFIED_CLIENT | #/legal/privacy, #/legal/terms, #/legal/disclosures | Versioned static policy copy EN/UR |
| 09 | Terms and disclosures | VERIFIED_CLIENT | #/legal/privacy, #/legal/terms, #/legal/disclosures | Versioned static policy copy EN/UR |
| 10 | Sign in | VERIFIED_CONNECTED | #/login #/register #/verify-email #/forgot-password #/reset-password | M11 auth endpoints, cookie session, bilingual errors |
| 11 | Registration | VERIFIED_CONNECTED | #/login #/register #/verify-email #/forgot-password #/reset-password | M11 auth endpoints, cookie session, bilingual errors |
| 12 | Email verification | VERIFIED_CONNECTED | #/login #/register #/verify-email #/forgot-password #/reset-password | M11 auth endpoints, cookie session, bilingual errors |
| 13 | Forgot password | VERIFIED_CONNECTED | #/login #/register #/verify-email #/forgot-password #/reset-password | M11 auth endpoints, cookie session, bilingual errors |
| 14 | Reset password | VERIFIED_CONNECTED | #/login #/register #/verify-email #/forgot-password #/reset-password | M11 auth endpoints, cookie session, bilingual errors |
| 15 | Onboarding | VERIFIED_CLIENT | #/onboarding, #/learn, settings | Client preferences (device-local, labelled); no server profile claim |
| 16 | Knowledge assessment | VERIFIED_CLIENT | #/onboarding, #/learn, settings | Client preferences (device-local, labelled); no server profile claim |
| 17 | Market and language setup | VERIFIED_CLIENT | #/onboarding, #/learn, settings | Client preferences (device-local, labelled); no server profile claim |
| 18 | Experience selection | VERIFIED_CLIENT | #/onboarding, #/learn, settings | Client preferences (device-local, labelled); no server profile claim |
| 19 | Dashboard | BLOCKED_CONTRACT | #/saved shows honest unavailable | No saved-research/activity/feed/notification contract (saved analyses endpoint absent) |
| 20 | Personalized feed | BLOCKED_CONTRACT | #/saved shows honest unavailable | No saved-research/activity/feed/notification contract (saved analyses endpoint absent) |
| 21 | Recent activity | BLOCKED_CONTRACT | #/saved shows honest unavailable | No saved-research/activity/feed/notification contract (saved analyses endpoint absent) |
| 22 | What changed | BLOCKED_CONTRACT | #/saved shows honest unavailable | No saved-research/activity/feed/notification contract (saved analyses endpoint absent) |
| 23 | Notifications | BLOCKED_CONTRACT | #/saved shows honest unavailable | No saved-research/activity/feed/notification contract (saved analyses endpoint absent) |
| 24 | Global overview | VERIFIED_CONNECTED | #/market | GET macro indicators (Treasury/BLS/BEA adapters); unavailable series shown as not available |
| 25 | PSX overview | BLOCKED_DATA | #/market (no PSX label substitution) | PSX market data permission/cohort pending; US data never relabelled |
| 26 | US overview | VERIFIED_CONNECTED | #/market | GET macro indicators (Treasury/BLS/BEA adapters); unavailable series shown as not available |
| 27 | Indices | BLOCKED_CONTRACT | no nav shell | No indices/sectors/heatmap/movers/calendar contract |
| 28 | Index details | BLOCKED_CONTRACT | no nav shell | No indices/sectors/heatmap/movers/calendar contract |
| 29 | Sector overview | BLOCKED_CONTRACT | no nav shell | No indices/sectors/heatmap/movers/calendar contract |
| 30 | Sector analysis | BLOCKED_CONTRACT | no nav shell | No indices/sectors/heatmap/movers/calendar contract |
| 31 | Market heatmap | BLOCKED_CONTRACT | no nav shell | No indices/sectors/heatmap/movers/calendar contract |
| 32 | Movers | BLOCKED_CONTRACT | no nav shell | No indices/sectors/heatmap/movers/calendar contract |
| 33 | Most active | BLOCKED_CONTRACT | no nav shell | No indices/sectors/heatmap/movers/calendar contract |
| 34 | Market calendar | BLOCKED_CONTRACT | no nav shell | No indices/sectors/heatmap/movers/calendar contract |
| 35 | Global search | VERIFIED_CONNECTED | #/search, #/companies | Company search + directory endpoints, degraded-search bilingual notice |
| 36 | Company directory | VERIFIED_CONNECTED | #/search, #/companies | Company search + directory endpoints, degraded-search bilingual notice |
| 37 | Screener | BLOCKED_CONTRACT | no nav shell | No screener/saved-screen/Shariah/dividend-discovery contract |
| 38 | Advanced screener | BLOCKED_CONTRACT | no nav shell | No screener/saved-screen/Shariah/dividend-discovery contract |
| 39 | Saved screens | BLOCKED_CONTRACT | no nav shell | No screener/saved-screen/Shariah/dividend-discovery contract |
| 40 | Results | BLOCKED_CONTRACT | no nav shell | No screener/saved-screen/Shariah/dividend-discovery contract |
| 41 | Shariah screen | BLOCKED_CONTRACT | no nav shell | No screener/saved-screen/Shariah/dividend-discovery contract |
| 42 | Dividend discovery | BLOCKED_CONTRACT | no nav shell | No screener/saved-screen/Shariah/dividend-discovery contract |
| 43 | Company overview | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 44 | Profile | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 45 | Income statement | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 46 | Balance sheet | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 47 | Cash flow | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 48 | Ratios | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 49 | Profitability | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 50 | Growth | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 51 | Liquidity and solvency | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 52 | Efficiency | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 53 | Historical trends | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 54 | Valuation | BLOCKED_DATA | #/company valuation/price sections | Price provider not selected (owner/supervisor decision); metrics show not available with reason |
| 55 | Dividend analysis | BLOCKED_CONTRACT | company sections show not available | No dividend/news/governance/ownership (13F/Form 4) contract |
| 56 | Financial health | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 57 | Company risk | VERIFIED_CONNECTED | #/company/<TICKER> tabs | Company report: statements, 26 metrics, trends, risk findings, evidence |
| 58 | Price and volume | BLOCKED_DATA | #/company valuation/price sections | Price provider not selected (owner/supervisor decision); metrics show not available with reason |
| 59 | News and announcements | BLOCKED_CONTRACT | company sections show not available | No dividend/news/governance/ownership (13F/Form 4) contract |
| 60 | Filings | VERIFIED_CONNECTED | #/company filings/events | Filing-events endpoint (dated events, coverage states EN/UR) |
| 61 | Governance | BLOCKED_CONTRACT | company sections show not available | No dividend/news/governance/ownership (13F/Form 4) contract |
| 62 | Ownership | BLOCKED_CONTRACT | company sections show not available | No dividend/news/governance/ownership (13F/Form 4) contract |
| 63 | Research summary | BLOCKED_CONTRACT | assistant explanation exists; saved draft absent | No saved-research draft persistence contract |
| 64 | Evidence inspection | VERIFIED_CONNECTED | evidence trace from any figure | Figure evidence endpoint; inputs, formula, source, period |
| 65 | Document viewer | BLOCKED_CONTRACT | original-document link only where returned | No document-viewer/page-highlight contract |
| 66 | Calculation inspector | VERIFIED_CONNECTED | evidence trace from any figure | Figure evidence endpoint; inputs, formula, source, period |
| 67 | Provenance | VERIFIED_CONNECTED | evidence trace from any figure | Figure evidence endpoint; inputs, formula, source, period |
| 68 | Conflict resolution | VERIFIED_CONNECTED | assistant/verifier conflict state | Claim verifier + premise correction; unresolved shown honestly |
| 69 | Missing and stale data | VERIFIED_CONNECTED | evidence trace from any figure | Figure evidence endpoint; inputs, formula, source, period |
| 70 | Quality and coverage | VERIFIED_CONNECTED | evidence trace from any figure | Figure evidence endpoint; inputs, formula, source, period |
| 71 | Historical snapshots | BLOCKED_CONTRACT | no nav shell | No saved snapshot list/restore contract |
| 72 | Claim verification | VERIFIED_CONNECTED | evidence trace from any figure | Figure evidence endpoint; inputs, formula, source, period |
| 73 | Macro dashboard | VERIFIED_CONNECTED | #/market macro | Macro endpoint with per-series unavailable reasons |
| 74 | Economic indicator | VERIFIED_CONNECTED | #/market macro | Macro endpoint with per-series unavailable reasons |
| 75 | Event timeline | VERIFIED_CONNECTED | #/company filing events | Filing-events endpoint; broader event engine not built |
| 76 | Exposure map | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 77 | Sector exposure | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 78 | Interest sensitivity | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 79 | Currency exposure | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 80 | Commodity exposure | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 81 | Policy developments | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 82 | Market move explainer | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 83 | Scenario calculator | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 84 | Scenario results | BLOCKED_CONTRACT | no nav shell | Exposure/scenario services are future scope; no client-side simulation |
| 85 | Company comparison | VERIFIED_CONNECTED | #/peers, company peers | Peer comparison endpoint, median/range only, exclusions listed |
| 86 | Industry peers | VERIFIED_CONNECTED | #/peers, company peers | Peer comparison endpoint, median/range only, exclusions listed |
| 87 | Metric comparison | VERIFIED_CONNECTED | #/peers, company peers | Peer comparison endpoint, median/range only, exclusions listed |
| 88 | Risk comparison | VERIFIED_CONNECTED | #/company risk + peers | Risk findings endpoint; dimension comparison from returned findings |
| 89 | Saved comparisons | BLOCKED_CONTRACT | no nav shell | No saved-comparison persistence contract |
| 90 | Assistant | VERIFIED_CONNECTED | #/assistant | Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL |
| 91 | Conversation history | VERIFIED_CONNECTED | #/assistant | Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL |
| 92 | Company chat | VERIFIED_CONNECTED | #/assistant | Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL |
| 93 | Document chat | BLOCKED_CONTRACT | no nav shell | No document-chat/excerpt contract |
| 94 | Answer verification | VERIFIED_CONNECTED | #/assistant | Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL |
| 95 | Conflicting answer | VERIFIED_CONNECTED | #/assistant | Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL |
| 96 | Abstention | VERIFIED_CONNECTED | #/assistant | Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL |
| 97 | Voice | VERIFIED_CONNECTED | #/assistant | Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL |
| 98 | Urdu explanations | VERIFIED_CONNECTED | #/assistant | Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL |
| 99 | Watchlists | VERIFIED_CLIENT | sidebar watchlist (device-local) | Browser-local list only, labelled; not synced, no server claim |
| 100 | Watchlist detail | VERIFIED_CLIENT | sidebar watchlist (device-local) | Browser-local list only, labelled; not synced, no server claim |
| 101 | Bookmarks | BLOCKED_CONTRACT | #/saved honest unavailable | No bookmarks/notes/snapshots/alerts contract |
| 102 | Notes | BLOCKED_CONTRACT | #/saved honest unavailable | No bookmarks/notes/snapshots/alerts contract |
| 103 | Saved snapshots | BLOCKED_CONTRACT | #/saved honest unavailable | No bookmarks/notes/snapshots/alerts contract |
| 104 | Change history | BLOCKED_CONTRACT | #/saved honest unavailable | No bookmarks/notes/snapshots/alerts contract |
| 105 | Alerts | BLOCKED_CONTRACT | #/saved honest unavailable | No bookmarks/notes/snapshots/alerts contract |
| 106 | Reports dashboard | BLOCKED_CONTRACT | no nav shell | No report builder/saved-report contract |
| 107 | Report builder | BLOCKED_CONTRACT | no nav shell | No report builder/saved-report contract |
| 108 | Report customization | BLOCKED_CONTRACT | no nav shell | No report builder/saved-report contract |
| 109 | Preview | BLOCKED_CONTRACT | no nav shell | No report builder/saved-report contract |
| 110 | Saved reports | BLOCKED_CONTRACT | no nav shell | No report builder/saved-report contract |
| 111 | Report evidence | BLOCKED_CONTRACT | no nav shell | No report builder/saved-report contract |
| 112 | Downloads | VERIFIED_CONNECTED | evidence bundle download | Evidence export endpoint (login-gated, raw close withheld) |
| 113 | Portfolio dashboard | BLOCKED_CONTRACT | no nav shell | No educational-portfolio contract; no seeded holdings |
| 114 | Holdings | BLOCKED_CONTRACT | no nav shell | No educational-portfolio contract; no seeded holdings |
| 115 | Transactions | BLOCKED_CONTRACT | no nav shell | No educational-portfolio contract; no seeded holdings |
| 116 | Performance | BLOCKED_CONTRACT | no nav shell | No educational-portfolio contract; no seeded holdings |
| 117 | Allocation | BLOCKED_CONTRACT | no nav shell | No educational-portfolio contract; no seeded holdings |
| 118 | Portfolio risk | BLOCKED_CONTRACT | no nav shell | No educational-portfolio contract; no seeded holdings |
| 119 | Learning dashboard | VERIFIED_CLIENT | #/learn | Approved educational content EN/UR, device-local progress |
| 120 | Glossary | VERIFIED_CLIENT | #/learn | Approved educational content EN/UR, device-local progress |
| 121 | Ratio lessons | VERIFIED_CLIENT | #/learn | Approved educational content EN/UR, device-local progress |
| 122 | Statement tutorial | VERIFIED_CLIENT | #/learn | Approved educational content EN/UR, device-local progress |
| 123 | Risk fundamentals | VERIFIED_CLIENT | #/learn | Approved educational content EN/UR, device-local progress |
| 124 | Interactive exercises | VERIFIED_CLIENT | #/learn | Approved educational content EN/UR, device-local progress |
| 125 | Profile | VERIFIED_CONNECTED | #/account, #/settings | Profile/password/delete endpoints; sessions list not exposed by contract |
| 126 | Account and security | VERIFIED_CONNECTED | #/account, #/settings | Profile/password/delete endpoints; sessions list not exposed by contract |
| 127 | Appearance and accessibility | VERIFIED_CLIENT | #/settings | Theme/language/market preferences, persisted device-local |
| 128 | Language and market | VERIFIED_CLIENT | #/settings | Theme/language/market preferences, persisted device-local |
| 129 | Notification settings | BLOCKED_CONTRACT | settings section absent | No notification-preferences contract |
| 130 | Privacy controls | VERIFIED_CONNECTED | #/account, #/settings | Profile/password/delete endpoints; sessions list not exposed by contract |
| ADM-01 | Admin dashboard | VERIFIED_CONNECTED | #/admin (admin role only) | Admin user list/disable endpoints; normal role denied |
| ADM-02 | Users | VERIFIED_CONNECTED | #/admin (admin role only) | Admin user list/disable endpoints; normal role denied |
| ADM-03 | Roles | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-04 | Companies | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-05 | Markets | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-06 | Providers | VERIFIED_CONNECTED | #/sources + health | Source status from health endpoint; provider admin editing absent |
| ADM-07 | Documents | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-08 | Review queue | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-09 | Reconciliation | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-10 | Events | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-11 | Exposures | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-12 | Knowledge base | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-13 | Audit log | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-14 | System settings | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| ADM-15 | Backup and recovery | BLOCKED_CONTRACT | no nav shell | No admin contract for this workspace |
| DEV-01 | System health | VERIFIED_CONNECTED | #/sources health status | GET /api/v1/health |
| DEV-02 | Data explorer | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-03 | API console | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-04 | Provider monitor | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-05 | Ingestion monitor | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-06 | Extraction inspector | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-07 | Normalization inspector | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-08 | Calculation tester | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-09 | Risk tester | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-10 | Peer tester | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-11 | Evidence pipeline | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-12 | Snapshot inspector | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-13 | Retrieval inspector | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-14 | Decision gate | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-15 | Claim verifier | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-16 | Scenario tester | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-17 | Benchmarks | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-18 | Automated tests | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-19 | Application logs | BLOCKED_CONTRACT | no nav shell | No authorized developer/QA read contract; internal records stay out of product |
| DEV-20 | Roadmap tracker | SUPERSEDED | #/demo195/* -> not-found | Demonstration retired in FE-02; regression test in shell.test.tsx |
| SYS-01 | Loading | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-02 | Empty | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-03 | Insufficient evidence | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-04 | Conflicting evidence | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-05 | Outdated information | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-06 | Unsupported company | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-07 | Unsupported market | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-08 | Offline | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-09 | Connection error | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-10 | Expired session | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-11 | Access denied | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-12 | Page missing | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-13 | Internal error | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-14 | Maintenance | VERIFIED_STATE | shared states in production views | Loading/empty/error/denied/not-found components with recovery actions |
| SYS-15 | Offline demonstration | SUPERSEDED | #/demo195/* -> not-found | Demonstration retired in FE-02; regression test in shell.test.tsx |
| FUT-01 | Pricing | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-02 | Billing | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-03 | Broker partnership | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-04 | Institutional dashboard | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-05 | Organization management | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-06 | Team research | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-07 | Shared reports | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-08 | White label | VERIFIED_CLIENT | #/settings appearance | Theme preview is the real appearance setting; no white-label service |
| FUT-09 | API documentation | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-10 | API key management | BLOCKED_CONTRACT | no nav shell | API-key backend exists; no authorized frontend key-management surface approved yet |
| FUT-11 | Data licensing | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-12 | International markets | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-13 | Advanced portfolio | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-14 | Collaborative research | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
| FUT-15 | Enterprise usage | BLOCKED_CONTRACT | no nav shell | Commercial scope separate; no approved published contract/pricing |
