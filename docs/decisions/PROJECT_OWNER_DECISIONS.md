# Project Owner Decisions (Category D)

Decisions only the owner makes. Internal team decisions (A–C) do not wait
on these except where activation touches protected files or external state.

## Decided / standing

- Three-scope separation (A core FYP / B personal research / C commercial);
  Scope A first; B/C never block A.
- Equal Pakistan+US product direction; web+mobile both full; FR-1–FR-24
  unchanged, FR-25–FR-30 enhancements, RS-1 separate.
- Free providers only (no budget), via adapters; Yahoo rejected, Tiingo
  backup only; primary paid price provider not picked.
- Competitor study and scraping: later, confirmation pending — scraping not
  approved; official sources/annual-report PDFs are ground truth meanwhile.
- Nothing built/pushed/sent/paid without explicit per-item approval.
- RM-08 frozen for the current assignment.

## Awaiting owner (evidence prepared, no action taken)

| Item | Evidence | Effect of approval |
|---|---|---|
| Golden fixture changes AMZN/MSFT/NVDA | `../validation/GOLDEN_CHANGE_JUSTIFICATION.md`, `../remediation/closure-golden-owner-review.md` | Fixtures + calculator conventions may be committed together |
| Commit (and separately push) of the uncommitted RM-02–RM-07 tree (~188 paths @ `2600d95`) | `../remediation/RM_02_TO_07_FINAL_REPORT.md` | Drift gate can be verified on a committed tree; thesis numbers can be finalized |
| Activation of D103 thresholds + D102 window in config (values decided internally) | `FINANCIAL_DECISIONS_V1.md`, `D102_FILING_OBSERVATIONS.md`, `IMPLEMENTATION_CHANGE_PLAN.md` | Threshold legs start firing; threshold_version bump; snapshots keep prior version |
| Manual benchmark sign-off C03/C06/C08 | `../remediation/closure-human-review-pack.md` | Human review completion (AI review cannot substitute) |
| Provider keys / live verification spend (BEA activation, price/LLM keys) | RM final report Table F | Live-shape verification; AUD-040 closure path |
| Thesis final numbers + supervisor send | `../thesis/THESIS_CHANGE_REGISTER.md` | Thesis sync can complete; nothing sent without approval |

No owner decision is recorded here as made unless stated above; silence is
not approval.
