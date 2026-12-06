---
id: DOC-ADR-0013
title: SDLC — iterative and incremental
version: 0.1
status: proposed
owner: TODO
last_updated: 2026-12-06
---

# ADR-0013: SDLC — iterative and incremental
Status: proposed (to confirm with supervisor)
Date: 2026-12-06
## Context
The project needs a named development method. The senior CoWorkConnect thesis names no SDLC model anywhere: its chapters run in order (introduction, literature review, analysis, design, implementation, testing, results, conclusion), but no method is named. The supervisor decides some things late, the price provider is still not decided, and a working prototype is needed this semester, before the final exam.
## Decision
The project follows an iterative and incremental method. The system is built in small rounds. Each round adds one working piece, the piece is tested, it is shown, and it is fixed before the next round starts. The bootstrap phases (Phases 0 to 8) and the build steps after them are the rounds, and the gates (Gate 0, Gate 1, Gate 2) are the points where the work is checked before the next round begins.
## Why
Waterfall does not fit: it means all requirements are finished, then all design, then all code, with testing only at the end. That would find problems too late to fix them, and it cannot handle late supervisor decisions or an undecided price provider. Iterative and incremental fits the semester plan: 50% of the project this semester is the first set of rounds, the rest follows in FYP-II. This decision is proposed by the team, to confirm with the supervisor, and is recorded in SRS section 3.11.1.
## Consequences
Work is planned in rounds with a check (gate) at the end of each round. Nothing is built in one big step. Testing happens in every round, not only at the end.
