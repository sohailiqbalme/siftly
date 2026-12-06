---
id: DOC-SECURITY-PRIVACY
title: Security and Privacy
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Security and Privacy

## Rules (NFR-5)
- Provider and LLM keys stay in server settings only. Never sent to the browser or mobile app.
- All outside traffic uses HTTPS. Each API input is checked against a typed schema.
- No personal user data is sent to the LLM.
- Passwords are stored as hashes with a pinned modern library, never as plain text.
- Tokens expire after a fixed time. Login attempts are rate-limited. Login events are
  written to an audit log.
- No secrets in Git. Only `.env.example` with fake values.
- `TODO`: token storage choice, token expiry and lockout numbers (supervisor).
