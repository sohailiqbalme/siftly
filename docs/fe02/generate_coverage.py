#!/usr/bin/env python3
"""FE-02 coverage ledger generator.

Reads the historical 195-item inventory (docs/frontend195/tracker.json,
preserved as record) and maps every ID to its production disposition:
real route + real backend operation, genuine client-only task, shared
state, or an honest blocked/restricted/superseded disposition naming the
missing backend dependency. No ID is dropped; denominator stays 195.
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = json.loads((ROOT / "docs/frontend195/tracker.json").read_text())

VC = "VERIFIED_CONNECTED"
VCL = "VERIFIED_CLIENT"
VS = "VERIFIED_STATE"
BC = "BLOCKED_CONTRACT"
BD = "BLOCKED_DATA"
SUP = "SUPERSEDED"

# id -> (disposition, production route/state, backend operation or dependency)
M = {}
def put(ids, disp, route, dep):
    for i in ids.split():
        M[i] = (disp, route, dep)

put("01", VC, "#/ landing + search", "GET search/companies via api/client.ts searchCompaniesV3")
put("02 03 04 06", VCL, "#/ landing, #/about, #/docs", "Static approved copy; feature links resolve to production views")
put("05", VC, "#/sources", "GET /api/v1/health source config + sources view")
put("07", BC, "no public entry point", "No support-ticket/contact submission contract; no fake confirmation shown")
put("08 09", VCL, "#/legal/privacy, #/legal/terms, #/legal/disclosures", "Versioned static policy copy EN/UR")
put("10 11 12 13 14", VC, "#/login #/register #/verify-email #/forgot-password #/reset-password", "M11 auth endpoints, cookie session, bilingual errors")
put("15 16 17 18", VCL, "#/onboarding, #/learn, settings", "Client preferences (device-local, labelled); no server profile claim")
put("19 20 21 22 23", BC, "#/saved shows honest unavailable", "No saved-research/activity/feed/notification contract (saved analyses endpoint absent)")
put("24 26", VC, "#/market", "GET macro indicators (Treasury/BLS/BEA adapters); unavailable series shown as not available")
put("25", BD, "#/market (no PSX label substitution)", "PSX market data permission/cohort pending; US data never relabelled")
put("27 28 29 30 31 32 33 34", BC, "no nav shell", "No indices/sectors/heatmap/movers/calendar contract")
put("35 36", VC, "#/search, #/companies", "Company search + directory endpoints, degraded-search bilingual notice")
put("37 38 39 40 41 42", BC, "no nav shell", "No screener/saved-screen/Shariah/dividend-discovery contract")
put("43 44 45 46 47 48 49 50 51 52 53 56 57", VC, "#/company/<TICKER> tabs", "Company report: statements, 26 metrics, trends, risk findings, evidence")
put("54 58", BD, "#/company valuation/price sections", "Price provider not selected (owner/supervisor decision); metrics show not available with reason")
put("55 59 61 62", BC, "company sections show not available", "No dividend/news/governance/ownership (13F/Form 4) contract")
put("60", VC, "#/company filings/events", "Filing-events endpoint (dated events, coverage states EN/UR)")
put("63", BC, "assistant explanation exists; saved draft absent", "No saved-research draft persistence contract")
put("64 66 67 69 70 72", VC, "evidence trace from any figure", "Figure evidence endpoint; inputs, formula, source, period")
put("65", BC, "original-document link only where returned", "No document-viewer/page-highlight contract")
put("68", VC, "assistant/verifier conflict state", "Claim verifier + premise correction; unresolved shown honestly")
put("71", BC, "no nav shell", "No saved snapshot list/restore contract")
put("73 74", VC, "#/market macro", "Macro endpoint with per-series unavailable reasons")
put("75", VC, "#/company filing events", "Filing-events endpoint; broader event engine not built")
put("76 77 78 79 80 81 82 83 84", BC, "no nav shell", "Exposure/scenario services are future scope; no client-side simulation")
put("85 86 87", VC, "#/peers, company peers", "Peer comparison endpoint, median/range only, exclusions listed")
put("88", VC, "#/company risk + peers", "Risk findings endpoint; dimension comparison from returned findings")
put("89", BC, "no nav shell", "No saved-comparison persistence contract")
put("90 91 92 94 95 96 97 98", VC, "#/assistant", "Assistant ask/history/voice-transcribe endpoints; verifier, abstention, EN/UR RTL")
put("93", BC, "no nav shell", "No document-chat/excerpt contract")
put("99 100", VCL, "sidebar watchlist (device-local)", "Browser-local list only, labelled; not synced, no server claim")
put("101 102 103 104 105", BC, "#/saved honest unavailable", "No bookmarks/notes/snapshots/alerts contract")
put("106 107 108 109 110 111", BC, "no nav shell", "No report builder/saved-report contract")
put("112", VC, "evidence bundle download", "Evidence export endpoint (login-gated, raw close withheld)")
put("113 114 115 116 117 118", BC, "no nav shell", "No educational-portfolio contract; no seeded holdings")
put("119 120 121 122 123 124", VCL, "#/learn", "Approved educational content EN/UR, device-local progress")
put("125 126 130", VC, "#/account, #/settings", "Profile/password/delete endpoints; sessions list not exposed by contract")
put("127 128", VCL, "#/settings", "Theme/language/market preferences, persisted device-local")
put("129", BC, "settings section absent", "No notification-preferences contract")
put("ADM-01 ADM-02", VC, "#/admin (admin role only)", "Admin user list/disable endpoints; normal role denied")
for i in range(3, 16):
    put(f"ADM-{i:02d}", BC, "no nav shell", "No admin contract for this workspace")
M["ADM-06"] = (VC, "#/sources + health", "Source status from health endpoint; provider admin editing absent")
put("DEV-01", VC, "#/sources health status", "GET /api/v1/health")
for i in range(2, 20):
    put(f"DEV-{i:02d}", BC, "no nav shell", "No authorized developer/QA read contract; internal records stay out of product")
put("DEV-20 SYS-15", SUP, "#/demo195/* -> not-found", "Demonstration retired in FE-02; regression test in shell.test.tsx")
for i in range(1, 15):
    put(f"SYS-{i:02d}", VS, "shared states in production views", "Loading/empty/error/denied/not-found components with recovery actions")
for i in range(1, 16):
    put(f"FUT-{i:02d}", BC, "no nav shell", "Commercial scope separate; no approved published contract/pricing")
M["FUT-08"] = (VCL, "#/settings appearance", "Theme preview is the real appearance setting; no white-label service")
M["FUT-10"] = (BC, "no nav shell", "API-key backend exists; no authorized frontend key-management surface approved yet")

rows = []
for r in SRC:
    disp, route, dep = M[r["id"]]
    rows.append({
        "id": r["id"], "group": r["group"], "title": r["title"],
        "original_implementation": "demo195 templated panel (retired)",
        "production_route_or_state": route,
        "data_origin": "real backend" if disp == VC else ("client-only" if disp in (VCL, VS) else "none — honest unavailable"),
        "dependency_or_operation": dep,
        "disposition": disp,
        "demo_removed": True,
    })
assert len(rows) == 195 and len({r["id"] for r in rows}) == 195
counts = Counter(r["disposition"] for r in rows)
out = {"denominator": 195, "counts": dict(counts), "items": rows}
(ROOT / "docs/fe02/FE02_COVERAGE.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
lines = ["# FE-02 coverage — all 195 surfaces", "",
         f"Denominator: 195. Counts: {dict(counts)}", "",
         "| ID | Surface | Disposition | Production route/state | Operation / dependency |",
         "|---|---|---|---|---|"]
for r in rows:
    lines.append(f"| {r['id']} | {r['title']} | {r['disposition']} | {r['production_route_or_state']} | {r['dependency_or_operation']} |")
(ROOT / "docs/fe02/FE02_COVERAGE.md").write_text("\n".join(lines) + "\n")
print(counts, "total", len(rows))
