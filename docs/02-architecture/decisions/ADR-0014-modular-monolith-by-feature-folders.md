---
id: DOC-ADR-0014
title: Modular monolith and by-feature folders
version: 0.1
status: proposed
owner: TODO
last_updated: 2026-12-06
---

# ADR-0014: Modular monolith and by-feature folders
Status: proposed (to confirm with supervisor)
Date: 2026-12-06
## Context
The project needs a named architecture style and a named folder structure. The senior CoWorkConnect thesis names no architecture style: it used Django, which gives its own structure, with MySQL, and its chapters disagree about the frontend (React in Chapter 3, HTML, CSS and plain JavaScript in Chapters 4 and 5) and about the deployment. It also states no folder-structure rule; it only names its config files. Our stack is already fixed (React 19 + TypeScript, React Native, Python + FastAPI + Pydantic v2, PostgreSQL 18 on Supabase, Docker, pytest) and must be the same in the text, the diagrams and the code.
## Decision
Architecture style: modular monolith. One backend and one database, split into strict modules (M1 to M11). Each module has its own public API (FR-22) and its own files, and other modules reach it only through that API. The web app and the mobile app share the same backend and the same verified results.
Folder structure: by feature, by module. Top level is split by platform (backend, frontend, mobile, docs, specs, infra). Inside the backend, folders are split by module (one folder per module). Shared things live in core/ (settings, logging, errors) and contracts/ (shared data shapes) only. Tests are split by type (unit, integration, golden, invariants, fixtures). The frontend and the mobile app follow the same by-feature rule when screens grow.
File rule: one file, one function — a file does exactly the one job its name says, nothing else. There is no limit on lines: a file is split only when it starts doing a second job, not when it reaches a number. There are no utils/ or misc/ folders.
## Why
Microservices are not used: eleven separate services and eleven databases are far more setup, deployment and failure points than a team of four students can carry. A modular monolith gives the same clean boundaries without that cost, and if one module ever needs to become its own service later, its public API already makes that possible. Folders by feature keep everything about one module in one place, so when a file fails, the error names the file and the team knows exactly where to look. This decision is proposed by the team, to confirm with the supervisor, and is recorded in SRS section 3.11.2 to 3.11.4.
## Consequences
One deployable backend, one database. Modules stay independent through their public APIs. New code goes into the module folder it belongs to, never into a shared pile. The detailed naming rules live in docs/03-design/coding-standards.md.
