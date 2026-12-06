---
id: DOC-ARCHITECTURE
title: System Architecture
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# System Architecture

## Overview
Web app and mobile app share one backend and one set of verified results. The pipeline is
deterministic: data → validation → metrics → risk and peers → evidence. The LLM only
explains validated results. M11 (accounts) is cross-cutting and never imports feature modules.
If one module is empty or broken, the rest of the system must still work (fault isolation).

## Data flow
```mermaid
flowchart LR
    SEC[SEC EDGAR
filings, XBRL] --> M1[M1 Acquisition]
    PRICE[Licensed price provider
TBD, via price adapter] --> M1
    M1 --> M2[M2 Validation
+ canonical model]
    M2 --> M3[M3 Metrics]
    M3 --> M4[M4 Risk + divergence]
    M3 --> M5[M5 Peer comparison]
    M3 --> M6[M6 Evidence + reporting]
    M4 --> M6
    M5 --> M6
    M6 --> M7[M7 Explanation
+ verification]
    M7 --> M8[M8 Assistant]
    M11[M11 Accounts
+ login] -. protects .-> M8
    M11 -. protects .-> M6
    M8 --> WEB[Web app
React]
    M8 --> MOB[Mobile app
React Native]
    M6 --> WEB
    M6 --> MOB
```

## Modules
M1 acquisition (O2), M2 validation and canonical model (O2), M3 metrics (O3),
M4 risk and divergence (O4), M5 peer comparison (O5), M6 evidence and reporting (O6),
M7 explanation and verification (O7), M8 assistant (O7), M9 web and mobile interface (O8),
M10 testing and evaluation (O9), M11 accounts and login (O8).

## Adapters
- Filings adapter: SEC EDGAR (data.sec.gov, free, no key, 10 requests/second).
- Price adapter: licensed provider, TBD. Tiingo backup only. Yahoo rejected.
- Any market is added through a data adapter. No hard-coded market logic.
- LLM adapter: provider and model TBD. The LLM only explains validated results.

## Unknown details
`TODO`: price provider, LLM provider/model, charting library, E2E test tools, token storage
choice (httpOnly cookies or another safe method, with a reason), token expiry and lockout
numbers, email verification required or optional.
