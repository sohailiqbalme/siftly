---
id: DOC-DATABASE
title: Database Design
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Database Design

## Database
PostgreSQL 18 on Supabase. Migrations with Alembic. No tables yet (Alembic is initialised
in Phase 6 with no tables).

## Tables (planned, from the SRS Word file)
- Company, FinancialStatement, PriceBar, MetricResult, RiskFinding, PeerComparison,
  AnalysisSnapshot, EvidenceRecord.
- User, LoginAudit (FR-19, M11). User fields: id, name, email UNIQUE, password_hash, role,
  bio, language_preference, email_verified, created_at. A User owns saved analyses and
  assistant history (one-to-many).
- `TODO`: full schema with columns, types and relationships.

## Rules
- Analysis snapshots are immutable.
- Every figure has provenance (EvidenceRecord).
- Auth data is stored securely. Passwords are hashes, never plain text.
