---
id: DOC-ADR-0015
title: Password Hashing Algorithm (Argon2id)
version: 0.1
status: proposed
owner: team
last_updated: 2026-12-06
---

# ADR-0015: Password hashing with Argon2id

Status: proposed (confirm with Sohail / supervisor; SRS FR-19.10 allows Argon2 or bcrypt)
Date: 2026-12-06

## Context
FR-19.10 requires passwords to be stored as hashes using a pinned modern hashing library
(Argon2 or bcrypt), never as plain text. Keeping the choice unpinned blocks M11
implementation and security testing (NFR-10).

## Decision
Pin **Argon2id** via `argon2-cffi` using OWASP Password Storage Cheat Sheet defaults
(library `PasswordHasher` with Argon2id parameters). Wrap hashing behind a single-purpose
module (`m11_accounts/domain/password_hasher.py`) so only one file knows the algorithm.

## Why
1. OWASP Password Storage Cheat Sheet recommends Argon2id as the primary choice for new
   systems (memory-hard, GPU/ASIC-resistant, side-channel hardened).
2. SRS FR-19.10 explicitly permits pinning either Argon2 or bcrypt.
3. Isolating hashing in one domain file means swapping to bcrypt remains trivial if the
   team or supervisor prefers bcrypt.

## Consequences
- `argon2-cffi` is added to `backend/pyproject.toml` and pinned in `backend/uv.lock`.
- Plaintext passwords never enter logs, DB rows, or error responses.
