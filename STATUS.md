# STATUS

Last updated: 2026-12-06 by docs-agent

## Current phase
Bootstrap complete (Phases 0–8). Next: build, Step 1 (contracts + canonical model, M2), per BOOTSTRAP.md Section 7.

## Done
- Phase 0: sources read, understanding written (docs/00-charter/understanding.md)
- Phase 1: repository skeleton created (docs, specs, backend, frontend, mobile, infra)
- Phase 2: root files created (AGENTS.md, constitution.md, STATUS.md, README.md, CONTRIBUTING.md, CHANGELOG.md, .env.example, .gitignore)
- Phase 3: tooling (backend, frontend, mobile, infra, Makefile, pre-commit); `make check` passes
- Phase 4: docs skeleton and 12 ADRs (docs/, specs/ templates); FR table corrected to SRS Table 3.1
- Phase 5: module specs M1–M11 (spec.md, plan.md, tasks.md)
- Phase 6: backend foundation skeleton; `GET /health` returns OK; OpenAPI + frontend types generate
- Phase 7: test foundation (fake LLM fixture, golden README, 5 invariant tests skipped with reasons)
- Phase 8: CI workflow, PR template, CODEOWNERS placeholders, issue templates, bootstrap report; fresh-clone `make setup && make check` passes
- Docs 2026-12-06 (no code): FR-21 documentation section added (SRS Word file v3 backup saved; SRS now FR-1 to FR-21, section 3.9 formula catalogue with 26 formulas + 8 risk rules, references [24] Altman and [25] Graham and Dodd); `docs/04-specs/formulas.md` and `docs/04-specs/risk-rules.md` filled in full; `docs/01-requirements/srs.md` and `rtm.md` updated; BOOTSTRAP-v2.md updated to FR-1 to FR-21. Pushed 2026-12-06 in commit dd95bbe; SRS v3 uploaded to Drive.
- Docs 2026-12-06 (no code, same SRS edit, no new backup): FR-22 module APIs and public API added (API-first; SRS now FR-1 to FR-22); NFR-5 extended with the API-keys line; `docs/03-design/api.md` updated to v0.2; `docs/01-requirements/srs.md` and `rtm.md` updated; BOOTSTRAP-v2.md updated to FR-1 to FR-22 with hard rule 14 (API-first). Pushed 2026-12-06 in commit dd95bbe; SRS v3 uploaded to Drive.
- Docs 2026-12-06 (no code): FR-23 security and FR-24 error handling, reliability and recovery added (SRS Word file v4 backup saved; SRS now FR-1 to FR-24, 394 paragraphs, 22 tables, new section 3.10 risk register with Table 3.19 top 5 risks, glossary entries OWASP + Threat model); NFR-4/NFR-5/NFR-7/NFR-10 extended; `docs/05-quality/security-privacy.md` filled (v0.2) and `docs/06-management/risk-register.md` filled (v0.2, 12 risks); `docs/01-requirements/srs.md` and `rtm.md` updated; BOOTSTRAP-v2.md updated to FR-1 to FR-24 with hard rules 15–16. Pushed 2026-12-06 in commit dd95bbe; SRS v4 uploaded to Drive. FLAG: `.src/build_srs.py` still not updated — rebuilding the docx from that script would lose FR-21/FR-22/§3.9 AND FR-23/FR-24/§3.10; update the script before any rebuild.
- Docs 2026-12-06 (no code): SRS section 3.11 added — development method, architecture and code organisation (SRS Word file v5 backup saved; SRS now 409 paragraphs, 22 tables; §1.4.1 Scope, §1.4.3 Limitations and Chapter 3 intro updated; no FR renumbered). SDLC = iterative and incremental (not Waterfall), architecture = modular monolith (not microservices), folders by feature/by module, one file one function (no line limit — a file splits only when it starts a second job; correction 2026-12-06: the ~300-line limit was a suggestion, not a rule, and was removed everywhere). Each item was first confirmed against the senior CoWorkConnect thesis (gap-check report): the thesis names NO SDLC model and NO architecture style and states NO folder/file rule, so all of §3.11 is marked "proposed by the team, to confirm with supervisor" — not presented as senior practice. ADRs 0013 (SDLC) and 0014 (modular monolith + by-feature folders) added; `docs/02-architecture/architecture.md` extended; new `docs/03-design/coding-standards.md` (full file/naming rules, system-only detail); repo AGENTS.md hard rules extended to 20 (rules 14–16 from FR-22/FR-23/FR-24, previously pending, now copied in, plus 17–20); BOOTSTRAP-v2.md updated (737 → 746 lines, hard rules 17–20 in both lists, "What changed" item 24). FLAG: `.src/build_srs.py` still not updated — rebuilding the docx from that script would now also lose §3.11; update the script before any rebuild.
- Docs 2026-12-06 (no code): docs/ restructured — only the essential structured docs remain in the repo. Research notes (senior-thesis gap check, old-repo understanding) and the bootstrap report were removed from the repo and archived to `~/workspace/your_files/fyp-archive/` (byte-for-byte copies); source binaries (SRS/proposal/slides) removed from `docs/source/` (they live in Google Drive folder "BSCS FYP DOC" and `~/workspace/your_files/`); empty `meetings/` and `weekly/` folders removed. `docs/README.md` added as the entry point. References to `docs/source/` fixed in AGENTS.md, BOOTSTRAP.md, README.md, `docs/01-requirements/srs.md` and STATUS.md. Correction 2026-12-06: NO line-count rule — the ~300-line limit was a suggestion, not a rule, and was removed from AGENTS.md rule 20, `docs/03-design/coding-standards.md`, `docs/02-architecture/architecture.md`, ADR-0014, `docs/01-requirements/srs.md` and STATUS.md (the SRS Word file and BOOTSTRAP-v2.md fixes are the parent agent's job). Rule now: one file, one function — a file does exactly the one job its name says, and is split only when it starts a second job. Not pushed.

## In progress
- (empty)

## Next
- Gate 2: bootstrap approved by Sohail 2026-12-06 (pushed to siftly main, remote head dd95bbe). Next: build Step 1 (contracts + canonical model, M2).
- Verify `docker compose up` on a machine with Docker (not verified here — no Docker on this machine).

## Blocked / open questions
- See docs/00-charter/understanding.md, "Open questions" (12 items), and the bootstrap report (archived at ~/workspace/your_files/fyp-archive/docs/06-management/bootstrap-report.md).
- Supervisor confirmation still owed for: provisional NFR targets, price provider, LLM provider/model/cost, charting library, E2E test tools, FR-19/FR-20 wording and open numbers, FR-21 wording (new 2026-12-06, show with FR-19/FR-20), FR-22 wording (new 2026-12-06, show with FR-19/FR-20/FR-21), FR-23/FR-24 wording (new 2026-12-06, show with FR-19 to FR-22), section 3.11 wording (new 2026-12-06, show with FR-19 to FR-24 — SDLC, modular monolith, folder structure, file rules: one file, one function, no line limit), 30-company list.
- Docker is not installed on this machine, so `docker compose up` cannot be verified here.
