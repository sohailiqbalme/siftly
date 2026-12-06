# Senior Thesis Gap Check — CoWorkConnect vs Our FYP SRS and Proposal

**Date:** 2026-12-06
**Status:** Review only. Nothing in this report is added to the SRS, the proposal, or any code. Every proposal below needs Sohail + supervisor (Dr. Jibran Mir) approval first.
**Our project:** AI-Based Investment Analysis and Decision Support System, FYP F-23-020, IIUI, BSCS. Group: Sohail Iqbal, M. Umar Hassan, Farhan Abid, Ubaid Azam. Supervisor: Dr. Jibran Mir.
**Senior thesis:** CoWorkConnect, by Abdullah Haroon (929-FOC/BSIT/F22) and Haider Ali (923-FOC/BSIT/F22), supervisor Mr. Imran Saeed, IIUI, 2026. 107 PDF pages, 24,982 words.

## How this check was done

The senior thesis is a scanned PDF with no text layer, so it was read page by page, visually, in four chunks (PDF pp. 1–27, 28–54, 55–80, 81–107). Every claim below gives the thesis section and the printed page number.

**Page numbers:** printed page = PDF page − 13 (PDF p. 14 is printed p. 1). The Turnitin cover (PDF p. 1) and the Turnitin report (PDF pp. 102–107) have no printed numbers.

Our side was read from the files themselves: the SRS Word file (Chapters 1–3, FR-1 to FR-18, NFR-1 to NFR-9), the proposal Word file (FR-1 to FR-14, M1–M10, O1–O9), BOOTSTRAP v2 (FR-19 / M11 login scope as currently written), and Phase 0 `understanding.md`.

**Standing rules for this whole project (Sohail, voice call 2026-12-06):** build the complete project to industry standards and production-ready — NOT as a side project. Everything done completely and exactly right, first time, so nothing has to be done or redone afterwards. This applies end to end: code quality, testing, docs, security, deployment. Everything universal and modular, with fault isolation: if one module is empty or broken, the rest of the system must still work and still give results.

## Short answer

1. **Login is the biggest gap.** Our SRS says, in plain words: "No user account or login requirement was given in the proposal. None is added here." (SRS Chapter 3 intro, before §3.1). The proposal has no login at all. The senior thesis has login as a full, specified feature — registration, login, JWT, bcrypt password hashing, profile, password change, two roles. We can borrow its shape, but we must fix its holes (no logout flow, no password reset, no email verification, no token expiry, no password rules, no account deletion, and a contradiction about the admin role — see §1.4).
2. **The senior thesis is a useful template, not a perfect one.** Its best gifts are: a complete front matter set, a use-case table format, one activity + one sequence diagram per workflow, a test-case table format with UAT, a user manual chapter, API/database appendices, a glossary, and an honest Limitations + Future Work pair. Its flaws — unnumbered requirements, qualitative NFRs with no numbers, almost no in-text citations, diagram inconsistencies, a user manual with captions but no screenshots — must NOT be copied. Our SRS already avoids the first two (numbered FR-1 to FR-18, measurable NFR-1 to NFR-9); we must keep it that way.
3. **Two new proposals come out of this check:** proposed FR-19 login (Section 2) and proposed FR-20 public cover / landing page, LATER (Section 3). Both are proposals only.

---

## 1. Login / auth in the senior thesis — exactly what they had

### 1.1 What they built

| Item | What the thesis says | Where |
|---|---|---|
| Registration | "Users can create accounts and securely log in to the platform." Registration fields in tests: "Valid name, email and password" — no other fields are ever stated. | §1.3, printed p. 3; Test ST-1.1, printed p. 63 |
| Login | Email + password. "When a user successfully provides valid login credentials, the backend authenticates the account and generates a JWT." | §5.2.3, printed p. 57; Fig. 3.8, printed p. 36 |
| Password storage | bcrypt hashing, never plain text. "User credentials are stored as bcrypt password hashes rather than plain-text passwords." No cost factor, no library name, and it is first mentioned only in Chapter 5 (§5.4, printed p. 60), not in the design chapter. | §5.4, printed p. 60; §6.2.1, printed p. 66 |
| Token | JWT. "Following successful login, the backend provides a JWT token that is included in subsequent requests to protected endpoints through the Authorization: Bearer <token> header." | §1.7, printed pp. 8–9 |
| Token storage | Browser localStorage: "stores the JWT token and user information in browser storage." | §4.9.1, printed p. 54 |
| Sessions | No server sessions. "JWT-based sessions" is used loosely for stateless tokens. No expiry time is ever given; "token expiration" is only listed as an environment variable. No refresh flow. | §5.2.1, printed p. 56; §5.5, printed p. 60 |
| Roles | Two roles: normal user and administrator. "The implemented system supports user and admin roles." A `role` field sits on the `users` table. Role-based UI: the interface shows different functions per role. | §4.2, printed p. 47; Fig. 4.5, printed p. 52 |
| Admin powers | Manage coworking-space records (create, update, delete) and view/update booking records. No admin dashboard page, no user-management admin function, no admin page in the frontend page list. | §4.2, printed p. 47; §4.8, printed pp. 52–53 |
| Profile | "Users can view and update their profile information and manage their account details." Profile fields: name, email, password, role, bio. Includes "password-related operations" and "user-profile searching". | §1.4, printed p. 4; §4.2, printed p. 47; Fig. 4.5, printed p. 52 |
| Password change | "The system shall allow users to change their account password." (FR, §3.1, printed p. 22.) No flow or diagram for it. | §3.1, printed p. 22 |
| Logout | Exists only in the API table: POST `/logout`, "Logout authenticated user, JWT Required". No use case, no flow, no diagram, and no mention in the user manual. | Appendix C, printed p. 82 |
| Public vs gated | Browsing is public: "Authenticated and unauthenticated users can browse available coworking spaces." Creating, listing, posting, joining, registering for events all need login. | §1.3, printed p. 3; Fig. 3.3, printed p. 31 |
| Secrets | "Environment-dependent values such as the Django secret key, JWT secret, token expiration, and database connection details are maintained through environment variables rather than being embedded directly in the source code." Debug mode off in production. | §5.5, printed pp. 60–61 |
| API surface (auth) | POST `/register` (Public), POST `/login` (Public), POST `/logout` (JWT), GET `/profile` (JWT), PUT `/profile` (JWT). 28 endpoints total in Appendix C. | Appendix C, printed pp. 82–83 |
| Testing of login | Test ST-1.1 registration valid; ST-1.2 registration invalid/incomplete → rejected; ST-1.3 login valid → succeeds; ST-1.4 login wrong password → rejected with error; ST-1.5 profile update; ST-1.6 unauthenticated access to protected function → restricted. All "Pass". | Table 6.1, printed pp. 63–64 |

### 1.2 Their own stated limits on login (honest, and useful for us)

- "No email verification or password recovery: The current authentication implementation does not provide email verification or a password-reset workflow." (§1.4, printed p. 5)
- "No dedicated space-owner role: The current system primarily distinguishes between normal users and administrators." (§1.4, printed p. 5)
- Future work lists the fix: "Enhanced Security — email verification, password recovery, stronger session management, rate limiting, and more comprehensive automated security testing." (§8.4, printed p. 76)

### 1.3 What the thesis does NOT have on login (gaps we must NOT copy)

- No forgot-password / password-reset flow anywhere.
- No email verification / account confirmation step.
- No token/session expiry time, no refresh, no revocation.
- No password rules (minimum length, complexity) anywhere.
- No account deletion.
- No definition of how anyone gets the admin role (no admin registration, no role assignment, no admin use case).
- No logout use case or flow (only the API table entry).
- JWT stored in browser localStorage, readable by any injected script (XSS risk). No httpOnly-cookie alternative is discussed.
- No JWT library ever named (no `djangorestframework-simplejwt`, no Django auth, no PyJWT).
- The `users` table in Chapter 4 has `role` but no `created_at`; in Chapter 3 it has `created_at` but no `role` — the role story rests on a field that does not exist in the analysis chapter (see §5.2).

### 1.4 The admin-role contradiction (important — do not copy)

The thesis contradicts itself on roles, in three places:

- §3.1 (printed p. 22) and §3.2 Security (printed p. 24) require administrator functionality, administrator-only operations, and role-based authorisation for administrators. §3.1 also says only "authorized administrators" may create, update and delete coworking-space records.
- §3.3 (printed p. 25) then says: "CoWorkConnect follows a single-user-role approach… **There is no separate administrator role within the system.**"
- Chapter 7 (§7.1.1, printed p. 68) says listing is "available to authenticated users without requiring a separate administrator account", and the Glossary (printed pp. 86–88) has **no "Role" term and no "Administrator/Admin" term at all**.

So the same document both requires an admin role and denies it, and never says who can create a space (admin only, or any logged-in user). **Our FR-19 must define roles once, in one place, and use the same words everywhere.** Proposed wording is in Section 2.

### 1.5 What our SRS is missing on login

Everything in §1.1 above. In detail, against our own files:

- **SRS:** no login requirement at all. Chapter 3 intro states it plainly: "No user account or login requirement was given in the proposal. None is added here. If the supervisor asks for accounts later, it will be added as a new numbered requirement." There are 2 actors only (Retail Investor / Student User, Developer / Maintainer — SRS §3.3), 6 detailed use cases (Tables 3.4–3.9: search, view analysis, compare peers, ask assistant, change rule threshold, switch language / mobile), no user table in the ERD (Figure 3.7: Company, FinancialStatement, PriceBar, MetricResult, RiskFinding, PeerComparison, AnalysisSnapshot, EvidenceRecord — no User), and NFR-5 (Security) says "No personal user data is sent to the LLM" but has no user-data rules at all, because there are no users yet.
- **Proposal:** no login, no accounts, no registration, no password, no roles anywhere. Its actors are the user and the Developer / Maintainer (§3.1). Its final deliverable (§5.4) is a working web application with no accounts.
- **BOOTSTRAP v2 (already written, not yet approved by the supervisor):** FR-19 / M11 already scopes login as registration, login, logout, password reset, change password, profile, delete account, sessions/tokens, rate limiting, lockout, admin role (minimal: view users, disable account), audit log, keys/tokens encrypted at rest, and a future encrypted BYOK key store in the design only (BYOK itself NOT built). That scope is **wider** than the senior thesis (which has no logout flow, no reset, no lockout, no rate limiting, no delete account, no audit log) and **narrower** in one way (admin is minimal, not a content manager). Section 2 below turns that scope into proper SRS wording, with the senior thesis as the model for the parts it does well.
- **Gap in BOOTSTRAP v2 found by this check:** its FR short-name table is shifted by one (it labels FR-3 "Financial metrics", FR-4 "Risk", etc.; the SRS Table 3.1 says FR-3 is validation, FR-4 metrics, FR-5/FR-6 risk, FR-7/FR-8 peers, FR-9/FR-10 provenance/report, FR-11 explanation, FR-12 assistant, FR-13 scope guard, FR-14 not-advice notice). Phase 0 `understanding.md` already flagged this (Difference 2). The FR-19 wording in Section 2 uses the SRS numbering, not the prompt's table.

---

## 2. Proposed FR-19 — user accounts and login (PROPOSAL ONLY)

**Status: PROPOSAL for Sohail + Dr. Jibran Mir approval. Not decided. Nothing here is in the SRS yet.** If approved, add it as FR-19 in SRS Table 3.1, add module M11 (Accounts and login) to Table 3.2, add the use cases below to §3.3, add the diagrams to §3.4/§3.5, add the `users` table to the ERD (Figure 3.7) and class diagram (Figure 3.6), and update NFR-5 (Security) as noted in §2.4. BOOTSTRAP v2 already contains this scope; this section gives it proper SRS wording.

### 2.1 Proposed FR-19 wording (plain words, Must)

> **FR-19 — User accounts and login.** The system shall allow a user to create an account and log in, and shall keep the user's saved work private to that user.
>
> - FR-19.1 Registration: the system shall allow a new user to register with a name, an email address and a password. The email address must be unique. A missing or invalid field is rejected with a clear message, and no account is created.
> - FR-19.2 Login: the system shall allow a registered user to log in with email and password. On success it shall issue a token that the user sends with later requests. On wrong credentials it shall reject the login with a clear error and grant nothing.
> - FR-19.3 Logout: the system shall allow a logged-in user to log out. After logout the token no longer works.
> - FR-19.4 Password change: the system shall allow a logged-in user to change their own password. The old password must be correct first.
> - FR-19.5 Password reset: the system shall allow a user who forgot their password to reset it through a link sent to their registered email address. The link expires after a short, fixed time.
> - FR-19.6 Profile: the system shall allow a logged-in user to view and update their own profile (name, email, bio / language preference). The user shall not see or change another user's profile.
> - FR-19.7 Delete account: the system shall allow a logged-in user to delete their own account, after asking once to confirm. Deleting the account removes the user's saved work or anonymises it, as the supervisor decides (see open question Q4).
> - FR-19.8 Roles: the system shall have exactly two roles, defined once here and used everywhere: **User** (a registered investor/student — the normal user) and **Admin** (a maintainer account). Only an Admin may view the user list and disable a user account. No other admin power exists. There is no third role. (This fixes the senior thesis contradiction in §1.4.)
> - FR-19.9 Login gate: the system shall require login for deep analysis and for saved work — viewing a saved analysis, saving an analysis, and assistant history. The public cover page (proposed FR-20, Section 3) needs no login.
> - FR-19.10 Security: passwords shall be stored as hashes with a modern hashing library (Argon2 or bcrypt — team to pin one, `TODO(team)`), never as plain text. Tokens shall expire after a fixed time and shall be sent only over HTTPS, never in a web address. Login attempts shall be rate-limited, and an account shall lock for a fixed time after repeated failed logins. Login events shall be written to an audit log. No personal user data shall be sent to the LLM (extends NFR-5).
> - FR-19.11 Email verification: the system shall send a verification email on registration. (Open question Q3: required before first login, or optional? The senior thesis did NOT have this and listed it as a limitation — we propose to include it.)

What this borrows from the senior thesis, and what goes beyond it:

| Item | Senior thesis | Proposed FR-19 |
|---|---|---|
| Registration (name, email, password) | Yes (§3.1, printed p. 22; ST-1.1) | Yes, FR-19.1, + email uniqueness stated |
| Login + JWT token | Yes (§5.2.3, printed p. 57) | Yes, FR-19.2, token type/expiry to be pinned in design (not localStorage by default — see §2.4) |
| Logout | API table only, no flow | Yes, FR-19.3, with a real flow |
| Password change | FR only, no flow | Yes, FR-19.4 |
| Password reset | Explicitly NOT built (§1.4, printed p. 5) | Yes, FR-19.5 (new) |
| Profile view/update | Yes (§1.4, printed p. 4) | Yes, FR-19.6 |
| Delete account | Not present | Yes, FR-19.7 (new) |
| Roles (user/admin) | Contradicted (§1.4) | Yes, FR-19.8, defined once |
| Rate limiting, lockout, audit log | Future work only (§8.4, printed p. 76) | Yes, FR-19.10 (new) |
| Email verification | Explicitly NOT built | Yes, FR-19.11, scope to confirm (Q3) |

### 2.2 Proposed use cases (same table format as the senior thesis §3.3.2, printed pp. 27–29 — Actor / Pre-condition / Post-condition / Main Flow / Alternate Flow)

**Use case 7 — Register and log in (new).** Actor: Visitor (not logged in) / User. Pre-condition: the user has no account, or has an account. Main flow: (1) the user opens the login page and chooses Register or Login; (2a) for Register: the user enters name, email, password, the system checks the fields and that the email is not already used, creates the account with the password stored as a hash, and sends a verification email; (2b) for Login: the user enters email and password, the system checks them, and on success issues a token and opens the user's home; (3) the system shows only the functions allowed for that user's role. Alternate flow: missing/invalid field, email already used, or wrong password — the system rejects the attempt with a clear message and grants nothing. Post-condition: the user is logged in and the token is active, or the user stays logged out.

**Use case 8 — Manage profile and password (new).** Actor: User (logged in). Pre-condition: the user is logged in. Main flow: (1) the user opens their profile; (2) the user changes name, bio or language preference and saves — the system stores the change; (3) to change the password, the user enters the old password and a new password — the system checks the old password first, then stores the new hash. Alternate flow: wrong old password, or new password too short — the system rejects the change and keeps the old password. Post-condition: the profile and/or password is updated.

**Use case 9 — Reset a forgotten password (new).** Actor: Visitor. Pre-condition: the user has an account but forgot the password. Main flow: (1) the user asks for a reset and enters their email; (2) the system sends a reset link to that email (if the email exists — the message shown is the same either way, so no one can test which emails exist); (3) the user opens the link and sets a new password; (4) the link stops working after use. Alternate flow: expired or already-used link — the system rejects it and asks for a new reset. Post-condition: the user can log in with the new password.

**Use case 10 — Admin: view users and disable an account (new).** Actor: Admin. Pre-condition: the user is logged in as Admin. Main flow: (1) the Admin opens the user list; (2) the Admin disables a user account — that user can no longer log in, and their saved work is kept but hidden. Alternate flow: a non-admin tries to open the user list — the system refuses. Post-condition: the account is disabled (or re-enabled by the Admin).

**Changes to existing use cases:** the SRS use cases in Tables 3.4–3.9 gain a pre-condition line: "The user is logged in" for viewing a saved analysis, saving an analysis, and assistant history (FR-19.9). The public cover page (FR-20) needs no login and is a separate use case (Section 3).

### 2.3 Diagrams and tables to add to the SRS

Following the senior thesis pattern — one activity diagram + one sequence diagram per workflow (thesis §3.4/§3.5, printed pp. 29–41), which our SRS does not yet have in this form:

- **Figure 3.10 (new) — Activity diagram, register and log in.** Two paths like the thesis Figure 3.2 (printed p. 30): registration path and login path, each with validation, error branch, and token issue on success. Fix the thesis flaw: the "retry" branches must loop back to the input step, not end the flow (thesis Fig. 3.2 merges retry into the end node — §5.2, flaw 7).
- **Figure 3.11 (new) — Activity diagram, password reset.** Request link → email sent → open link → set new password → link used up. Expired/used link branch.
- **Figure 3.12 (new) — Sequence diagram, register and log in.** Participants: User, Web/Mobile app, API, Database. Messages: POST /register or POST /login → find user by email → verify password hash → issue token → store token on the client → open home; invalid branch: error, no token. Fix the thesis flaw: cover **both** registration and login in the sequence diagram (thesis Fig. 3.8, printed p. 36, shows login only, though its activity diagram covers both).
- **Figure 3.13 (new) — Sequence diagram, password reset.** Request reset → send email → open link → verify link → set new password → confirm.
- **ERD / class diagram additions:** a `users` table (fields: id, name, email UNIQUE, password_hash, role, bio, language_preference, email_verified, created_at) and a `login_audit` table (fields: id, user_id, event, time, result). Link: a User owns saved analyses and assistant history (one-to-many). Keep the field list **identical** in the class diagram, the ERD, and the database design — the thesis changes the user fields between chapters (§5.2, flaw 4).
- **Use-case diagram (Figure 3.1):** add a third actor, Admin, with only the "View users and disable account" use case. Keep the existing two actors. Give every use case in the diagram a detailed table — the thesis leaves 4 of its 10 use cases without a table (§5.2, flaw 3).
- **New test cases (Chapter 6 / M10):** copy the thesis test pattern (Table 6.1, printed pp. 63–64) and add the cases it lacks: logout works and the token stops working; password reset with a valid link works; expired/used link is rejected; wrong old password blocks a password change; non-admin cannot open the user list; repeated failed logins lock the account; unauthenticated request for a saved analysis is rejected. Unlike the thesis (27 cases, all "Pass", no failures, manual only — §5.2, flaw 9), our tests must be automated where possible and must record real failures.

### 2.4 NFR changes for login (proposed)

- **NFR-5 (Security) — extend:** "User passwords are stored as hashes with a pinned modern library, never as plain text. Tokens expire after a fixed time. Login attempts are rate-limited. Login events are written to an audit log. Personal user data is never sent to the LLM." (Provisional — confirm numbers with the supervisor: token expiry time, lockout time and attempt count.)
- **New NFR-10 (proposed) — Account security, measurable:** "On a fixed set of at least 20 login/security test cases (valid and invalid login, wrong password, expired token, non-admin access, rate limit, lockout, reset link expiry), 100% pass before release." (Provisional — to confirm with the supervisor. Our SRS currently has NFR-1 to NFR-9; this would be NFR-10.)
- **Token storage decision (do NOT copy the thesis):** the thesis stores the JWT in browser localStorage (§4.9.1, printed p. 54), which any injected script can read. Our design must choose httpOnly cookies or another safe storage and record the choice with a reason in the design chapter. Do not leave it unstated as the thesis does.
- **Modularity / fault isolation (standing rule):** M11 must fail safely on its own. If login is down, the public cover page and any already-public information must still open; a login failure must never break the analysis engines. This is Sohail's standing rule (see the header of this report).
