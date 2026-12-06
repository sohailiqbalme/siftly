---
id: DOC-DATABASE
title: Database Design
version: 0.2
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Database Design

## Database
PostgreSQL 18 on Supabase (SQLAlchemy 2 + Alembic in `backend/alembic/`).

## Implemented Tables (M11 — `0001_m11_accounts.py`)
- **`users`**: `id` (PK), `name`, `email` (UNIQUE), `password_hash` (Argon2id), `role` (`User` | `Admin`), `bio`, `language_preference` (`en` | `ur`), `email_verified`, `is_active` (D3 — flag for SRS table update), `failed_login_count`, `locked_until`, `created_at`.
- **`user_sessions`**: `id` (PK), `token_hash` (SHA-256, UNIQUE), `user_id` (FK → `users.id` ON DELETE CASCADE), `expires_at`, `revoked_at`, `created_at`.
- **`one_time_tokens`**: `id` (PK), `token_hash` (SHA-256, UNIQUE), `user_id` (FK → `users.id` ON DELETE CASCADE), `purpose` (`password_reset` | `email_verify`), `expires_at`, `used_at`, `created_at`.
- **`login_audit`**: `id` (PK), `user_id` (indexed, retained on account deletion with no personal data), `event`, `time`, `result`.

## Planned Tables (M1–M8)
- `Company`, `Exchange`, `Market`, `Instrument`, `FinancialStatement`, `PriceBar`, `MetricResult`, `RiskFinding`, `PeerComparison`, `AnalysisSnapshot`, `EvidenceRecord`.
- `TODO`: full schema for M1–M8 tables in Step 1/Step 3+.

## Rules
- Analysis snapshots are immutable.
- Every figure has provenance (`EvidenceRecord`).
- Passwords are stored as Argon2id hashes; session and one-time tokens are stored as SHA-256 hashes only.
