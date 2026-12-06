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

---

## 3. Proposed FR-20 — public cover / landing page (PROPOSAL ONLY, LATER)

**Status: PROPOSAL for Sohail + Dr. Jibran Mir approval. LATER — not now. Build order does NOT change: backend and initial things first; the cover page and login-gated deep analysis come later.** This comes from Sohail on the voice call, 2026-12-06. The senior thesis supports the pattern: public browsing with no login, login needed for actions (§1.3, printed p. 3; Fig. 3.3, printed p. 31; Appendix C "Public / As Implemented" vs "JWT Required", printed pp. 82–83).

### 3.1 Proposed FR-20 wording (plain words, Must — when built)

> **FR-20 — Public cover / landing page.** The system shall have a public cover page that needs no login and no account. It shall give complete information about the project: what the system is, how it works (data → validation → metrics → risk and peers → evidence → verified explanation), its features, its evidence approach (every figure traced to its source), and its limits (educational tool, no buy/sell/hold advice, no price prediction, no trading). It shall show, in plain words, what needs login and what does not.
>
> - FR-20.1: the cover page shall be open to anyone, with no login, no sign-up, and no account needed to view it.
> - FR-20.2: deep analysis and anything beyond the cover page — viewing a company analysis, saving an analysis, assistant history, reports — shall require login / sign-up first (FR-19.9). A visitor who tries to open them shall be sent to the login page, with a clear message.
> - FR-20.3: the cover page shall be in English and Urdu, with the same language switch as the rest of the system (FR-17), and shall use neutral finance icons only, with no AI icons (FR-18).
> - FR-20.4: the cover page shall be built LATER, after the backend and the initial modules work. It is not part of the first build steps.

### 3.2 What to add to the SRS if approved

- One new use case: "View the cover page" (actor: Visitor, no login needed; main flow: open the page, read what the system is and how it works, choose to log in or register; alternate flow: visitor selects a deep-analysis link — system sends them to login).
- One line in the public-vs-gated boundary table (like the thesis Appendix C Authentication column): every route marked Public or Login required, with no vague labels. The thesis marks five GETs "Public / As Implemented" (Appendix C, printed pp. 82–83) — do not copy that vagueness; each route must say Public or Login required, definitely.
- Build-order note in the SRS and in BOOTSTRAP v2 Section 7: FR-20 is Step 11 (interface) or later, never before the backend works.

---

## 4. Other things the senior thesis has that our SRS / proposal do NOT have — ranked

Ranked by usefulness for our project. Each item says: thesis reference, what it would mean for us, and Adopt / Adapt / Skip with a reason. Proposals only — nothing is added to the SRS by this report.

### Rank 1 — ADOPT: A complete front-matter set and document structure

- **Thesis:** Title page; Final Approval (committee: external examiner, internal examiner, supervisor); Dedication; Dissertation statement; Declaration; Acknowledgement; Project in Brief table (title, version, undertaken by, supervised by, dates started/completed, tools, system used); Abstract; Table of Contents; References (20); Appendices A–F; Glossary (44 terms). (Front matter, printed pp. i–vii; TOC, PDF pp. 10–13; Glossary, printed pp. 86–88.)
- **Us:** Our SRS already has title, approval, dedication, declaration, acknowledgement, abstract, TOC, lists of figures/tables/abbreviations, and references [1]–[23]. It has **no Project in Brief table and no Glossary**. Add both to the final thesis document (not necessarily to the SRS itself): a one-page Project in Brief, and a Glossary covering at least Authentication, JWT, bcrypt, Authentication Token, User, User Profile, Role, Session, Evidence, FR, NFR, UAT, System Testing. The thesis glossary is a usable model, but fix its flaw: it claims alphabetical order and is not (printed pp. 86–88 — see §5.2, flaw 8).

### Rank 2 — ADOPT: Use-case tables in a fixed format, for every use case

- **Thesis:** every detailed use case has Actor / Pre-condition / Post-condition / Main Flow / Alternate Flow (§3.3.2, printed pp. 27–29). The alternate flow is the failure branch, every time.
- **Us:** our SRS Tables 3.4–3.9 already use a similar shape (Item / Detail with Actor, Pre-condition, Main flow, Other flow, Post-condition). Keep it, and use it for the new FR-19/FR-20 use cases in §2.2/§3.2. **Do not copy the thesis flaw:** 4 of its 10 diagram use cases have no table at all (Register for Event, Group Messaging, Contact Space Provider, Manage Profile — §5.2, flaw 3).

### Rank 3 — ADOPT: One activity diagram + one sequence diagram per workflow

- **Thesis:** six workflows, each with an activity diagram (§3.4, printed pp. 29–35) and a sequence diagram (§3.5, printed pp. 36–41). Our SRS has 2 activity + 2 sequence diagrams only (company analysis, assistant question — Figures 3.2–3.5). Add the same pairing for: register/login, password reset, and (later, in the design work) the evidence/verification flow. **Fix the thesis flaws when doing it:** retry branches must loop back to the input step (thesis Fig. 3.2 merges retry into the end node); every sequence diagram must show the auth/token step where login is required (thesis Fig. 3.13 shows none); use one canonical name per use case across diagram, tables and figures (the thesis renames the same use case three ways — §5.2, flaw 5).

### Rank 4 — ADOPT: A test-case table format, with UAT as a named method

- **Thesis:** 27 manual test cases in Tables 6.1–6.5, columns Test ID / Test Case / Test Data / Expected Result / Actual Result / Status, grouped by module (Authentication, Spaces, Community/Groups/Messaging, Events, Image Storage). UAT in §6.3 (printed p. 67): supervisor shown the system, representative users walk through register/login, explore, book, post, join group, message, register for event, then give feedback. (Printed pp. 62–67.)
- **Us:** our M10 / NFR-3 already require more than this (50-question set, 95% claims, 90% verifier detection, golden tests vs hand-calculated values for 10 companies, user study with 10–15 users). Adopt the **table format and the UAT walkthrough shape only**. Do NOT copy the substance: their testing is manual-only, 27/27 Pass with zero failures, no automated suite, no load test, no response-time figures (§6.2.1, printed pp. 66–67), and UAT records only praise with no participant count, no scores, no defects (§7.1.3, printed p. 70). Our UAT must record participant count, dates, tasks, scores and defects.

### Rank 5 — ADOPT: A User Manual chapter in the final thesis

- **Thesis:** §8.5 (printed pp. 77–79), one subsection per screen (login/registration, home, details, create, booking, profile, community, groups/messaging, events), Figures 8.1–8.13.
- **Us:** we will need this more than they did (web + mobile, English + Urdu, voice). Adopt the structure (one subsection per screen, in user order). Do NOT copy the execution: their figures are **captions only with no screenshots at all** (verified page by page, PDF pp. 90–92), there are no numbered steps, no field lists, no error cases, and no logout step. Our manual must have real screenshots, numbered steps, field lists, and error cases — and the text must not claim screenshots exist when they do not (their §8.5 intro claims screenshots that are not there).

### Rank 6 — ADOPT: Appendices for API, database, external services, and technology

- **Thesis:** Appendix A source-code repo link; Appendix B database schema reference (prose only); Appendix C consolidated API endpoint table (28 endpoints, with an Authentication column: Public vs JWT Required); Appendix D Cloudinary image storage reference (workflow: client compression → server processing → cloud URL stored with the record); Appendix F technology/configuration table (10 rows: layer → technology) plus a note that secrets live outside source code via environment config. (Printed pp. 82–85.)
- **Us:** adopt the pattern for our final document: an API table with an Authentication column (Public vs Login required — exact, no "Public / As Implemented" vagueness), a technology table, and an external-services reference for our providers (SEC EDGAR, price provider, LLM, voice). But improve each one: Appendix A must add commit hash/date, not a bare URL; Appendix B must contain the actual schema (tables/columns/relationships), not prose pointing at source code; Appendix C must list **all** endpoints (theirs omits the image-upload endpoint although image upload is a core feature).

### Rank 7 — ADOPT: Honest Limitations + Future Work, paired

- **Thesis:** §8.3 Limitations (printed p. 75, 9 items) and §8.4 Future Enhancements (printed p. 76, 11 items) mirror each other — each limit has a future item. Our SRS §1.4.3 already has Limitations; the final thesis should pair each with a Future Work item the same way. Adopt the future-work items that fit us: Advanced Notifications (in-app/email/push); Advanced Analytics dashboards; Enhanced Security (email verification, password recovery, session management, rate limiting); Mobile Application (we already have it in scope, not future). See Section 5 for the items that do not fit.

### Rank 8 — ADOPT: Results and Discussion chapter shape (§7.3 Challenges + Solutions)

- **Thesis:** Chapter 7 (printed pp. 68–72): functional validation results, performance observations, usability feedback, analysis of the integrated approach, and §7.3 Challenges Encountered and Solutions Adopted — 6 challenges, each Description + Solution (Challenge 2 is auth; Challenge 4 is frontend–backend REST/JSON communication).
- **Us:** adopt the §7.3 format for our Chapter 7. Our challenges will be different (evidence verification, price-provider licensing, Urdu RTL, voice), but the Description + Solution shape fits. Do NOT copy their Chapter 7 content rule: it reports **zero numbers** — no test counts, no pass/fail, no UAT scores, no performance figures (§7.1.2 admits no benchmarking was done). Our Chapter 7 must report the measured numbers (NFR-3, NFR-2, user-study results).

### Rank 9 — ADOPT: Per-tool justification in the Tools section

- **Thesis:** §1.7 (printed pp. 8–9) gives one paragraph per technology explaining why it was chosen, naming config files (vercel.json, wsgi.py, .python-version, requirements.txt) and what lives in the repo (README, API docs, setup, deployment, testing docs).
- **Us:** our SRS Table 1.1 already gives a Reason per tool. Keep that format, and use it as the place to record the price provider, LLM provider/model, charting library and test tools **once decided** — with the same one-paragraph justification each. Do not fill them with guesses before the decision.

### Rank 10 — ADOPT: Scope written as In Scope / Limitations / Known Constraints

- **Thesis:** §1.4 (printed pp. 4–6) has three honest sub-parts, including explicitly stating what is NOT built (no email verification, no password recovery, no payment gateway, no native mobile app, polling instead of WebSockets).
- **Us:** our SRS §1.4 already has Scope / Out of scope / Limitations. Strengthen it with the same honesty for our known gaps: price provider TBD, LLM TBD, charting library TBD, and the login scope (FR-19/FR-20) marked as proposed until the supervisor approves. This is already partly done in SRS §3.7 ("Two open points are recorded here so that they are not lost") — keep that habit.

### Rank 11 — ADAPT: Existing-platform review + comparison table (literature review)

- **Thesis:** §2.5 reviews Coworker, Deskpass, Meetup, Bevy, then §2.5.5 "Comparison with CoWorkConnect"; §2.6 compares integrated vs. separate platforms (Table 2.2, printed p. 20). (Printed pp. 17–21.)
- **Us:** our SRS §2.2/§2.5 already reviews FinChat and Simply Wall St with a comparison table (Table 2.1). **Adapt, not adopt as-is:** the thesis review has almost no in-text citations (claims like "A 2026 study…" and "A study of the Pakistan Library Automation Group…" with no author or key — §5.2, flaw 6). Our review must keep its citations ([12], [13], etc.) for every claim.

### Rank 12 — ADAPT: Project in Brief as a one-page fact sheet

- **Thesis:** printed p. vi — title, version, undertaken by, supervised by, dates started/completed, tools/technologies, "system used".
- **Us:** adapt it for the final thesis document (title, version, group, supervisor, dates, stack, and **deployment environment** instead of their dev-machine spec — their "System Used" is a laptop spec: Core i7 12th Gen, 32 GB RAM, Windows 10 — weak as a system specification).

### Rank 13 — SKIP (for now): Notifications, ratings/reviews, recommendations, provider verification

- **Thesis:** these are **future work only** (§8.4, printed p. 76): Advanced Notifications (in-app, email, push); Ratings and Reviews; Provider Verification and Moderation; Intelligent Recommendations; Advanced Analytics. The thesis does not have them either — it only lists them as future work, and §1.4 (printed p. 6) says notifications, reviews/ratings and recommendations are out of scope.
- **Us:** **Skip for the FYP.** None of these is in FR-1 to FR-18 or in the proposal. The pattern is useful (trust/verification mechanisms), but our equivalent is already in scope as evidence verification (FR-11) and the not-advice notice (FR-14). Do not add notifications/ratings as requirements. If the group wants one later, it goes through the supervisor as a new numbered requirement.

### Rank 14 — SKIP: Their testing method as a whole (manual-only)

- **Thesis:** "Testing was primarily conducted through manual, scenario-based verification" (§6.1, printed p. 62); "No formal automated test suite or load-testing benchmark is claimed"; "No dedicated automated testing framework is claimed as part of the delivered system."
- **Us:** **Skip as a method.** Our NFR-7 requires automated tests for every formula and rule with ≥80% coverage, and NFR-3 requires the 50-question measured evaluation. Adopt only the table format (Rank 4), not the manual-only method.

---

## 5. What NOT to copy — senior thesis flaws (and things that do not apply)

### 5.1 Flaws in the thesis — do not copy

1. **Unnumbered requirements, no traceability** (§3.1–3.2, printed pp. 22–25): 35 FR bullets and 24 NFR bullets, no IDs, nothing linking an FR to a use case, a diagram, or a test. Our FR-1 to FR-18 numbering is strictly better. Keep it; number FR-19/FR-20 sub-items too.
2. **Qualitative NFRs, zero numbers** (§3.2, printed pp. 24–25): "responsive interaction", "without unnecessary complexity", "understandable feedback" — none is testable. Our NFR-1 to NFR-9 carry thresholds (seconds, counts, %). Keep them, and give proposed NFR-10 a number too (§2.4).
3. **Almost no in-text citations** (Ch. 2, printed pp. 10–21): claims attributed to "Research describes…", "Studies have found…", "A 2026 study…" with no author, year, or reference key. Our SRS cites [1]–[23] in the text. Keep that.
4. **Admin-role contradiction** (§3.1/§3.2 vs §3.3, printed pp. 22–25; §7.1.1, printed p. 68): requires an admin role, then denies it, and never says who can create a space. Define roles once (§2.1, FR-19.8).
5. **Use-case name drift and missing tables:** "Register / Login" vs "User Authentication"; "Manage Community Posts" vs "Community Post Interaction" vs "Community Post Creation"; two use cases merged into one diagram without renaming; 4 of 10 use cases have no detailed table; Manage Profile has no activity or sequence diagram at all. One canonical name per use case, everywhere; every diagram use case gets a table.
6. **Registration has no sequence diagram** (Fig. 3.8, printed p. 36, shows login only, though Fig. 3.2 covers both paths). Cover both, or say so.
7. **Broken retry/error loops in activity diagrams:** Fig. 3.2 (printed p. 30) retry branches merge into the end node; Fig. 3.4 (printed p. 32) "Correct Information" ends the flow with no re-validation; Fig. 3.5 (printed p. 33) validation error ends the flow; Fig. 3.6 (printed p. 34) continues to "Send Message?" after a failed group creation. Retry must loop back to the input step.
8. **Auth missing from sequence diagrams:** only Fig. 3.8 shows the JWT; Fig. 3.13 (printed p. 41) event registration shows no login step although its FR and activity diagram require it.
9. **Entity and field names change between chapters:** Ch. 3 `CoworkingSpace`, `Group`, `Like` vs Ch. 4 `Space`, `CommunityGroup`, `PostLike`; `Booking` exists only from Ch. 4 onward; `users` gains `role` in Ch. 4 and loses `created_at`; `GroupMember` gains `role` only in Ch. 4; `Event` gains `creator_id` only in Ch. 4. Our SRS already keeps one set of names (Company, FinancialStatement, PriceBar, MetricResult, RiskFinding, PeerComparison, AnalysisSnapshot, EvidenceRecord — SRS Ch. 3 intro). Keep it, and add `users` the same way in every diagram.
10. **Stack contradictions between chapters:** Ch. 3 diagrams say "React Frontend" (Fig. 3.16, printed p. 43) and the Ch. 3 sequence text says "React frontend" (Fig. 3.8, printed p. 36); Ch. 4–5 say HTML/CSS/vanilla JavaScript everywhere, and React never appears again. **Cloudinary contradiction:** §4.1/§4.2 (printed pp. 45, 48) say images are stored in the application's uploads directory and "does not rely on Cloudinary", while Ch. 3 diagrams, §4.9.2, and all of Ch. 5 say Cloudinary is integrated. Pick one decision and keep it identical in text, diagrams, and code.
11. **Deployment diagram mismatch:** Fig. 3.17 (printed p. 44) deploys on Vercel; Fig. 4.1 (printed p. 46) drops Vercel entirely; §5.5 (printed p. 60) claims Vercel serverless deployment of the Django backend again.
12. **User-manual figures are captions with no screenshots** (§8.5, printed pp. 77–79): Figures 8.1–8.13 are bold caption lines only, verified page by page (PDF pp. 90–92), while the §8.5 intro claims the section documents the GUI "through individual interface subsections and screenshots". No numbered steps, no field lists, no error cases, no logout step. PDF p. 92 (printed p. 79) is mostly blank — the section ends one-third down the page.
13. **Reference 20 has no author** (printed p. 81); 5 of the 7 academic references (nos. 15–19) lack page numbers and/or volume details; 13 of 20 references are "(n.d.)" documentation pages. Our references must be complete.
14. **Appendices that are pointers, not content:** Appendix B is prose, not a schema (no tables, columns, types, or SQL — printed p. 82); Appendix C omits the image-upload endpoint and marks five GETs "Public / As Implemented"; Appendix E is titled "User Manual and Setup Guide" but contains no setup instructions (printed p. 84); Appendix A is a bare GitHub URL with no commit, branch, or date (printed p. 82).
15. **Leftover review markup baked into the pages:** numbered annotation badges and heavy pink/purple/green highlighting on many pages (title page, approval, dedication, declaration, abstract, TOC, Ch. 1–3, Ch. 7–8, References, Glossary); the Turnitin cover left as page 1 of the submitted PDF (PDF p. 1, submission ID 3013677992, 17-Aug-2026); the approval page names both examiners literally "ABC" with blank dates and signatures (printed p. i); the Declaration admits chatbot help (printed p. iv: "some help was taken from online sources and chatbots"); the running head on every Chapter 2 page reads "LITERATURE REVIEW & BACKGOUND" (missing R); the TOC skips §3.5.2 (3.5.1 jumps to 3.5.3); the Glossary claims alphabetical order and is not (printed pp. 86–88); template language left in the body ("This structure follows the provided Chapter 8 template", printed p. 73); a near-blank overflow page (printed p. 61, one bullet; printed p. 79, one-third full).

### 5.2 Things in the senior thesis that do NOT apply to our project — ignore

| Thesis item | Why it does not apply |
|---|---|
| Coworking-space discovery, listing, booking, provider contact (WhatsApp/email/website) | Different domain. Our "listing" is a company, not a space; our "booking" does not exist. Nothing to borrow except the public-vs-gated pattern (§1.3) and the duplicate-check pattern (§4.2: "prevents duplicate active bookings" — analogous to rejecting duplicate evidence/company records). |
| Community posts, comments, likes; groups and group messaging (polling) | No community feature in FR-1 to FR-18. Ignore as a feature. The polling-vs-WebSocket trade-off note (§4.2, printed p. 47) is still a useful habit to copy when our voice/analysis features face a similar choice. |
| Events and event registration | No events feature in our project. Ignore. The "already registered → show a message, do not create a duplicate" pattern (Fig. 3.7/3.13, printed pp. 35, 41) is the only transferable idea, and it is already covered by the duplicate-check pattern above. |
| Image upload + Cloudinary (client Canvas compression + server Pillow optimisation) | Our FRs have no image uploads. Ignore as a feature. The dual-layer handling pattern is relevant only if we ever accept user-uploaded evidence files — not in scope now. |
| Payments / online booking | The thesis explicitly does NOT have these either (§1.4, printed p. 5; §8.3, printed p. 75) — they are future work. Ignore for both projects. |
| Their stack (Django, MySQL, HTML/CSS/vanilla JS, Vercel, Cloudinary) | Our stack is already fixed in the proposal/SRS: React 19 + TypeScript, React Native, Python + FastAPI + Pydantic v2, PostgreSQL 18 on Supabase, Docker, pytest. Do not import their stack choices. Borrow only the **auth mechanism pattern** (JWT + bcrypt) and the **secrets discipline** (environment variables, debug off in production — §5.5, printed pp. 60–61). |
| Their "no native mobile app" limit | Does not apply — mobile (React Native, FR-15) is in our scope from the panel, not future work. |
| Turnitin 10% similarity, 92 sources | A fact about their submission, not a design item. The practice of appending the originality report is worth copying (Rank 9 in spirit), not the number. |

---

## 6. Open questions for Sohail / Dr. Jibran Mir

**Login scope (from this check):**

- **Q1. Approve FR-19 as worded in §2.1?** Or correct any part (roles, password reset, email verification, delete account)? Until approved, FR-19 stays a proposal and M11 stays unbuilt beyond the bootstrap skeleton.
- **Q2. Who is the Admin, and who creates the first Admin account?** One maintainer account created by the team (seeded, then password changed), or a supervisor account? How does anyone become Admin — there is no admin registration in the proposal.
- **Q3. Email verification — required before first login, or optional?** The senior thesis did not have it and listed it as a limit. Our proposal FR-19.11 includes it. If required, the team needs an email-sending service (which one? cost?).
- **Q4. Delete account — remove saved work, or anonymise it?** FR-19.7 leaves this open on purpose. Deleting analyses breaks the audit trail; anonymising keeps it. Supervisor to decide.
- **Q5. Token storage — httpOnly cookies or another safe method?** The thesis used browser localStorage (§4.9.1, printed p. 54), which is not safe enough to copy. The design chapter must record the chosen method with a reason.
- **Q6. Token expiry, lockout, and rate-limit numbers?** FR-19.10 and proposed NFR-10 need numbers (token lifetime, failed-attempt count, lockout time). Confirm with the supervisor; do not invent them.
- **Q7. Approve FR-20 (public cover page, LATER)?** And confirm the build order: backend and initial modules first, cover page later — never before the backend works.

**Other open questions this check touches:**

- **Q8. Confirm the SRS template with the supervisor** — is the senior CoWorkConnect thesis style (Chapters 1–3 as built, plus the front matter / appendices / glossary / user manual shape in this report) the accepted format? (Phase 0 open question 10.)
- **Q9. Fix the SRS heading defect?** The candidate company section sits unnumbered after §3.7 instead of as §3.8. (Phase 0 open question 9.)
- **Q10. Confirm the M11 login owner** in the Member 1–4 workload split (BOOTSTRAP v2: Member 4 or a shared owner, `TODO(team)`).
- **Q11. Confirm the 30-company / 5-sector candidate list** (approve or swap) — unchanged by this check, but login-gated saved analyses will be tested against those companies.
- **Q12. Confirm the NFR targets** (NFR-1 to NFR-9 provisional, plus proposed NFR-10 in §2.4) with the supervisor.

## 7. Sources used

- Senior thesis: `~/workspace/user/files/coworkconnect_thesis-2__1__0_18sm.pdf` — read page by page, visually, PDF pp. 1–107 (printed pp. i–vii, 1–88, plus Turnitin pp. 102–107). Page mapping: printed = PDF − 13.
- Our SRS: `~/workspace/your_files/fyp-srs-ai-investment-analysis/fyp-srs-ai-investment-analysis.docx` — Chapters 1–3, FR-1 to FR-18, NFR-1 to NFR-9, Tables 3.1–3.10, Figures 3.1–3.9.
- Our proposal: `~/workspace/user/files/IIUI_FYP_Proposal_AI_Investment_Analysis_0_noso.docx` — FR-1 to FR-14, M1–M10, O1–O9, §5.3 optional scope, §5.4 deliverable.
- BOOTSTRAP v2: `~/workspace/your_files/fyp-bootstrap-v2/BOOTSTRAP-v2.md` — FR-19/M11 scope, Section 7 build order (M11 Step 2), "Definition of done for 100%".
- Phase 0: `~/workspace/fyp-ai-investment-analysis/docs/00-charter/understanding.md` — Gate 0 understanding, Differences 1–8, Open questions 1–12.

## 8. What this report does NOT do

- It does **not** edit the SRS, the proposal, or any code. (Discussion/review only, per the task.)
- It does **not** start bootstrap Phase 1.
- It does **not** add FR-19 or FR-20 to the SRS. Both are proposals in §2/§3, waiting for Sohail + supervisor approval.
- It does **not** invent thesis contents. Every thesis claim cites a section and a printed page; where the scan was unclear, the chunk reports say so (in this read, all pages were legible; no claim needed a "could not verify" flag).
