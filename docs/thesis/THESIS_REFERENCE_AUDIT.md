# Thesis Reference Audit

Scope: references the amendment package relies on. The .docx reference list
itself was not inspected in this slice; prior audit (`THESIS_CLAIMS_AUDIT.md`,
v2→v3) found refs [1]–[47] all cited, [39]/[47] stale-gate, [6] placeholder
kept, no new published reference added. Latest check: 20 refs, five internal
project records, one 2026 reference to verify, novelty prior art to add.

| Ref | Source | Status | Action |
|---|---|---|---|
| [3] | SEC beginners' guide to financial statements (as cited in formulas.md) | In repo | Verify exact title/URL in thesis list; keep |
| [4] | Sloan (1996) accrual ratio | Original, well-known | Keep; no DOI/details added from memory |
| [5] | Piotroski (2000) F-Score | Original, well-known | Keep; signal-5 definition now matches original |
| [24] | Altman (1968) Z-Score | Original, well-known | Keep; coefficients/zones as documented |
| [25] | Graham and Dodd, *Security Analysis* (1934) | In repo | Keep |
| — | Damodaran (NYU Stern) margins by sector, Jan 2026 (via closure-doc summary) | Second-hand | **Do not cite in thesis until verified against the primary dataset**; threshold rationale can stand as team screening-parameter justification meanwhile |
| — | Internal records (SRS, specs, RM reports, gate logs) | Internal | Cite as project records, clearly labelled; refresh gate-log refs to final committed run |
| [6] | Placeholder (per claims audit) | Unresolved | Resolve or remove before submission; never fill by invention |

Rules: no fabricated authors, dates, DOIs, page numbers or URLs; every
in-text citation must resolve to the list and vice versa; competitor/
prior-art additions only from actually-read sources (competitor study is a
later task); citation format unchanged from the university template.
