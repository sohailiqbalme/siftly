# FE-02 backend gaps (handoff only; RM-08 untouched)

Each gap blocks the ledger IDs named in FE02_COVERAGE.md:
1. Saved research persistence (analyses, snapshots, comparisons, notes,
   bookmarks, alerts, activity, feed, notifications): ~20 IDs.
2. Market data surfaces (indices, sectors, heatmap, movers, calendar,
   PSX coverage, price provider decision): ~15 IDs.
3. Discovery (screener, saved screens, Shariah, dividend discovery): 6 IDs.
4. Company depth (dividends, news, governance, ownership/insiders/analyst,
   document viewer/chat, research draft): ~10 IDs.
5. Exposure/scenario services: 9 IDs. Reports builder/downloads: 6 IDs.
6. Educational portfolio: 6 IDs. Admin workspaces beyond users: 12 IDs.
7. Developer/QA read contracts: 18 IDs. Commercial contracts: 14 IDs.
8. Support/contact submission, notification preferences: 2 IDs.
Frontend already renders honest unavailable states or omits entry points;
no client-side simulation stands in for any of these.
