---
id: DOC-SRS
title: Software Requirements Specification
version: 0.1 (living copy mirroring SRS Word file v5)
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Software Requirements Specification (living copy)

> This file is a living copy of the SRS Word file (Google Drive folder "BSCS FYP DOC";
> local copy `~/workspace/your_files/fyp-srs-ai-investment-analysis/fyp-srs-ai-investment-analysis.docx`, Chapters 1–3). If this file and the Word file
> disagree, the Word file wins — report the conflict. Requirement numbering follows the
> SRS Word file, Table 3.1. Status of every item below: proposed.

## 1. Objectives
- O1: requirements, literature review, architecture, database design.
- O2: ingestion for at least 30 companies, 5+ sectors; flag 100% of seeded invalid records.
- O3: deterministic metrics. O4: risk rules (at least 8) and divergence detection.
- O5: peer comparison (median/range, no ranking). O6: evidence, provenance, reporting.
- O7: explanation, verification, assistant. O8: web + mobile interface, accounts and login.
- O9: testing and evaluation.

## 2. Functional requirements

- **FR-1** (Must, status: proposed): The system shall allow a user to search for and select a supported company by company name or ticker symbol.

- **FR-2** (Must, status: proposed): The system shall retrieve annual and quarterly financial statements (income statement, balance sheet and cash flow statement) for the selected company from SEC EDGAR XBRL data, and historical market prices and the valuation inputs needed for the analysis through a replaceable provider adapter for an approved market-data provider.

- **FR-3** (Must, status: proposed): The system shall validate retrieved data for completeness, duplicates, scale and unit errors and internal consistency, flag or reject records that fail validation, normalize validated data into a market-independent canonical model in which companies, instruments, exchanges, markets, currencies, statements and prices are modelled separately, and report for every analysis a data-quality and availability indicator that lists missing, stale or inconsistent inputs.

- **FR-4** (Must, status: proposed): The system shall calculate growth, profitability, liquidity, leverage, cash flow, efficiency and valuation metrics, each defined by a documented formula, required inputs and applicability rule; shall analyze the historical trends of revenue, earnings, margins, cash flow and valuation multiples over the available periods; and shall return 'not applicable' or 'insufficient data' with a reason, instead of a value, when a metric's inputs are missing or the metric does not apply to the company's type of business.

- **FR-5** (Must, status: proposed): The system shall evaluate a documented set of risk rules (liquidity, profitability, leverage, free cash flow, margin pressure and data quality) and detect predefined divergent signals, such as net income rising while operating cash flow falls, using deterministic rules. Each output shall be a structured finding that records the rule, inputs, threshold, affected periods and result, and shall be labelled either as a risk finding or as a neutral observation.

- **FR-6** (Should, status: proposed): The system shall allow rule thresholds to be configured without code changes and shall record the threshold version used in every finding.

- **FR-7** (Must (suggestion: Should), status: proposed): The system shall allow a user to select peer companies for comparison and shall suggest peers from a relevant sector, which the user may accept or change.

- **FR-8** (Must, status: proposed): The system shall compare the selected company with its peers on common ratios and growth rates, showing underlying values, differences and the peer median and range, and shall state whether the company is above or below the median without ranking companies or naming a best company. It shall report 'not comparable' with a reason when a metric does not apply to both companies or definitions differ, 'insufficient peers' when too few peers exist for a meaningful median, and shall flag differences in fiscal year-end and market-data dates.

- **FR-9** (Must, status: proposed): The system shall record provenance for every significant value and finding, including provider, reporting period, metric, input values, formula, result, rule, threshold, peer group and timestamp; shall label each output as a provider-retrieved value, a system-calculated value, a rule-produced finding or LLM-generated text; and shall store each completed analysis as an immutable snapshot so that reports and assistant answers remain traceable to the data on which they were based.

- **FR-10** (Must, status: proposed): The system shall present metrics, trends, findings and peer comparisons in tables and charts, and shall generate a structured company analysis report containing metrics, trends, findings, peer comparison and data-quality information, with an evidence view for each significant figure.

- **FR-11** (Must, status: proposed): The system shall generate plain-language explanations of findings from structured evidence only, without giving the LLM direct access to the database or to external sources, shall verify every numerical and evaluative statement against its supporting evidence before display, and shall show a deterministic answer if verification fails.

- **FR-12** (Must, status: proposed): The Fundamental Analyst Assistant shall accept natural-language questions about a selected company's analysis or a comparison, classify each question, identify the relevant metrics, periods, findings, definitions and rules, answer using only validated results, and show the metric, period, formula and source for each number it states.

- **FR-13** (Must, status: proposed): The assistant shall decline or redirect requests outside its scope, including buy, sell or hold advice, price predictions and personalized advice, and shall explain what it can answer; it shall avoid causal explanations that go beyond the available evidence or mark them clearly as hypotheses.

- **FR-14** (Must, status: proposed): The system shall display on report and assistant screens a notice that it is an educational decision-support tool and not regulated financial advice.

- **FR-15** (Must, status: proposed): The system shall provide a mobile application built with React Native that gives the same features as the web application — company search, metrics, trends, risk findings, peer comparison, reports, evidence views and the assistant — and uses the same backend and the same validated results. (Panel requirement.)

- **FR-16** (Must, status: proposed): The assistant shall accept spoken questions and shall read its answer aloud on request. Voice is an input and output method only. A spoken question goes through the same question classification, evidence use, claim verification and scope guard as a typed question, and a spoken answer is the same verified text. (Panel requirement.)

- **FR-17** (Must, status: proposed): The whole system, on web and mobile, shall be usable in English and in Urdu. The user shall be able to switch language at any time. Urdu text shall be shown right-to-left with correct layout direction. English is the default language. Numbers, tickers, formulas and source names stay unchanged in both languages. (Panel requirement.)

- **FR-18** (Must, status: proposed): No icon or image in the system shall present the system as an AI character. Robot, sparkle, magic-wand, brain and AI-badge icons shall not be used anywhere, on web or mobile. Only neutral finance and navigation icons shall be used, such as a chart, a table, a document and a search icon. (Panel requirement.)

- **FR-19** (Must, status: proposed): The system shall allow a user to create an account and log in, and shall keep the user's saved work private to that user. Detail in FR-19.1 to FR-19.11 below. (Added after the panel and group decision.)

- **FR-20** (Must (later), status: proposed): The system shall have a public cover page that needs no login and gives complete information about the project. Deep analysis needs login. The cover page is built later, after the backend works. Detail in FR-20.1 to FR-20.4 below.

- **FR-21** (Must, status: proposed): The system shall have a documentation section in the web app and the mobile app, open to everyone with no login, that gives the full formula catalogue, the risk rules, how the system works and its limits. Detail in FR-21.1 to FR-21.7 below. (Added after discussion with the user on 2026-12-06.)

- **FR-22** (Must, status: proposed): The system shall be API-first: every module (M1 to M11) shall have its own public API, and the same services shall serve the web app, the mobile app, and later outside users. Detail in FR-22.1 to FR-22.6 below. (Added after discussion with the user on 2026-12-06.)

- **FR-23** (Must, status: proposed): The system shall protect user accounts, API keys, the database, the LLM and the data feed against common attacks, and shall keep a written threat model. Detail in FR-23.1 to FR-23.8 below. (Added after discussion with the user on 2026-12-06.)

- **FR-24** (Must, status: proposed): The system shall fail safely, with one standard error shape, backups, rollback and staging before production. Detail in FR-24.1 to FR-24.7 below. (Added after discussion with the user on 2026-12-06.)

### FR-19 detail (from the SRS Word file)

- **FR-19.1** (status: proposed): Registration: a new user registers with a name, an email address and a password. The email address must be unique. A missing or invalid field is rejected with a clear message, and no account is created.

- **FR-19.2** (status: proposed): Login: a registered user logs in with email and password. On success the system issues a token that the user sends with later requests. On wrong credentials the login is rejected with a clear error and grants nothing.

- **FR-19.3** (status: proposed): Logout: a logged-in user can log out. After logout the token no longer works.

- **FR-19.4** (status: proposed): Password change: a logged-in user can change their own password. The old password must be correct first.

- **FR-19.5** (status: proposed): Password reset: a user who forgot their password can reset it through a link sent to their registered email address. The link expires after a short, fixed time (TBD).

- **FR-19.6** (status: proposed): Profile: a logged-in user can view and update their own profile (name, email, bio and language preference). The user shall not see or change another user's profile.

- **FR-19.7** (status: proposed): Delete account: a logged-in user can delete their own account, after asking once to confirm. Deleting the account removes the user's saved work or anonymises it, as the supervisor decides (TBD).

- **FR-19.8** (status: proposed): Roles: exactly two roles, defined once here and used everywhere: User (a registered investor or student) and Admin (a maintainer account). Only an Admin may view the user list and disable a user account. No other admin power exists. There is no third role.

- **FR-19.9** (status: proposed): Login gate: login is required for deep analysis and for saved work: viewing a saved analysis, saving an analysis, and assistant history. The public cover page (FR-20) needs no login.

- **FR-19.10** (status: proposed): Security: passwords are stored as hashes with a modern hashing library (Argon2 or bcrypt; the team will pin one), never as plain text. Tokens expire after a fixed time (TBD) and are sent only over HTTPS, never in a web address. Login attempts are rate-limited, and an account locks for a fixed time after repeated failed logins. Login events are written to an audit log. No personal user data is sent to the LLM.

- **FR-19.11** (status: proposed): Email verification: the system sends a verification email on registration. Whether verification is required before the first login, or optional, is TBD with the supervisor.

### FR-20 detail (from the SRS Word file)

- **FR-20.1** (status: proposed): The cover page shall be open to anyone, with no login, no sign-up, and no account needed to view it.

- **FR-20.2** (status: proposed): Deep analysis and anything beyond the cover page — viewing a company analysis, saving an analysis, assistant history, reports — shall require login or sign-up first (FR-19.9). A visitor who tries to open them shall be sent to the login page, with a clear message.

- **FR-20.3** (status: proposed): The cover page shall be in English and Urdu, with the same language switch as the rest of the system (FR-17), and shall use neutral finance icons only, with no AI icons (FR-18).

- **FR-20.4** (status: proposed): The cover page shall be built LATER, after the backend and the initial modules work. It is not part of the first build steps.

### FR-21 detail (from the SRS Word file)

- **FR-21** (status: proposed): Documentation section: the system shall have a documentation section in the web app and the mobile app, open to everyone with no login, that gives the full formula catalogue, the risk rules, how the system works and its limits.

- **FR-21.1** (status: proposed): In-app documentation section: the system shall have a documentation section in the web app and in the mobile app. It shall be open to everyone with no login needed. It shall be in English and Urdu, with the same language switch as the rest of the system (FR-17), and it shall use neutral finance icons only, with no AI icons (FR-18).

- **FR-21.2** (status: proposed): Formula catalogue: for every metric and rule the system calculates, the documentation shall give: the name; what it measures, in plain words; the formula; what each input means and where it comes from in the filing; the source (book, paper or standard, with a full reference); and one small worked example. The full catalogue is given in Section 3.9 of the SRS Word file and in `docs/04-specs/formulas.md`.

- **FR-21.3** (status: proposed): Risk rules documented: each of the 8 risk rules shall be documented the same way: what it checks, its threshold and where the threshold lives in config, and its source. The rules are listed in Section 3.9 of the SRS Word file and in `docs/04-specs/risk-rules.md`. A threshold number that is not final is marked provisional and confirmed with the supervisor; no threshold number is invented.

- **FR-21.4** (status: proposed): How it works: the section shall explain the pipeline step by step (data, then validation, then metrics, then risk and peers, then evidence, then verified explanation), what peer comparison shows (median and range, no ranking, no best company), and the limits (an educational tool, no buy, sell or hold advice, no price prediction, no trading).

- **FR-21.5** (status: proposed): References: the section shall link to the full reference list, and every formula entry shall cite its reference number.

- **FR-21.6** (status: proposed): The documentation shall match the code exactly: if a formula changes, the documentation changes in the same change, and the golden test for that formula is updated too. A formula with no documentation entry is not finished.

- **FR-21.7** (status: proposed): The documentation section shall be built with the interface (M9), after the backend and the first modules work, not before.

### FR-22 detail (from the SRS Word file)

- **FR-22** (status: proposed): Module APIs and public API: the system shall be API-first: every module has its own public API, and the same services can be used by the web app, the mobile app, and later by outside users.

- **FR-22.1** (status: proposed): Every module (M1–M11) shall have its own public API: a clear public interface (api.py only, per the existing module rule) and its own HTTP endpoints, so any module can be used on its own and no module reaches into another module's internals.

- **FR-22.2** (status: proposed): All universal things shall have their own API: the metrics, risk rules, peer comparison, evidence, report, assistant, accounts and documentation services are each reachable through their own API, so the same service can be used by the web app, the mobile app, and later by outside users.

- **FR-22.3** (status: proposed): The public API shall be industry standard and production ready: versioned (v1, version in the URL), OpenAPI documentation generated from the code, standard error shape, request IDs, structured logs, rate limiting, and API keys for access.

- **FR-22.4** (status: proposed): API keys shall be properly integrated and secure: keys are created per user/account, stored hashed (never in plain text), never logged, can be revoked and re-created, and are sent only in a header (never in a URL). This extends NFR-5.

- **FR-22.5** (status: proposed): Selling/sharing the API is a future possibility, not FYP-I scope: the design shall make it possible to share or sell API access later (keys, limits, usage logging per NFR-9), but no payment, billing, or public API marketplace is built now.

- **FR-22.6** (status: proposed): The API shall never expose anything the rules forbid: no advice, no prediction, no trading, and no raw data that the source licence forbids sharing — only calculated metrics, reports and verified explanations, with provenance.

### FR-23 detail (from the SRS Word file)

- **FR-23** (status: proposed): Security: the system shall protect user accounts, API keys, the database, the LLM and the data feed against common attacks, and shall keep a written threat model.

- **FR-23.1** (status: proposed): Threat model: the system shall document who may attack it and what they want: user accounts, API keys, the database, the LLM and the data feed. The threat list lives in the security document (`docs/05-quality/security-privacy.md`) and is reviewed before each release.

- **FR-23.2** (status: proposed): Common attacks (OWASP basics): no SQL injection (queries only through the ORM or parameterised queries, never built from user text); no cross-site scripting (no raw HTML shown to users); safe sessions (tokens in httpOnly cookies or another equally safe method with the choice and the reason recorded, never in browser localStorage); HTTPS only in production; security headers on.

- **FR-23.3** (status: proposed): Prompt injection: a user must never be able to trick the assistant into ignoring its rules, leaking data, or giving advice. The assistant only ever receives verified numbers and the user's question, never secrets, never raw filings, and never another user's data.

- **FR-23.4** (status: proposed): Secrets and libraries: no secret is stored in code, Git, logs or the browser. A key is rotated when a person leaves the team or when a key leaks. Dependency scanning runs on every build, and a known hole in a library blocks the build until it is fixed.

- **FR-23.5** (status: proposed): No personal data to the LLM: no personal user data is ever sent to the LLM. No password, token, API key or secret is ever logged.

- **FR-23.6** (status: proposed): Audit log: sensitive actions are written to an audit log (login, logout, password change, account disable, API key create, API key revoke), with who, what, when and the result. This links to the `login_audit` table in FR-19.

- **FR-23.7** (status: proposed): Rate limiting and lockout: login and the public API are rate-limited, and repeated failed logins lock the account. The numbers are provisional and will be confirmed with the supervisor.

- **FR-23.8** (status: proposed): Security testing: the login and security test set in NFR-10 covers the OWASP basics in FR-23.2 and FR-23.3, and the set is run before each release. Two-factor authentication (2FA) is not built now; it may be added later.

### FR-24 detail (from the SRS Word file)

- **FR-24** (status: proposed): Error handling, reliability and recovery: the system shall fail safely, with one standard error shape, backups, rollback and staging before production.

- **FR-24.1** (status: proposed): One standard error shape: every error has the same shape — a code, a plain message in English and in Urdu, and a request ID. A stack trace, a database error or a secret is never shown to the user.

- **FR-24.2** (status: proposed): Fail closed: if data is bad or a check fails, the system shows "not available" for that part, with a reason, and never shows a guessed number.

- **FR-24.3** (status: proposed): Outside services: every call to an outside service (SEC EDGAR, the price provider, the LLM) has a timeout, a retry with a pause, and a safe fallback. One dead provider never kills the whole system; the failed part shows "not available" and the rest keeps working (fault isolation).

- **FR-24.4** (status: proposed): Backups: the database is backed up, and a restore is tested, so the team knows the backup really works. The exact backup schedule is marked TODO(supervisor) and will be fixed with the supervisor.

- **FR-24.5** (status: proposed): Rollback: a new version that breaks must be reversible in minutes. The deployment document shall state the rollback steps before the release goes out.

- **FR-24.6** (status: proposed): Health check and logs: the system has a health endpoint and structured logs with request IDs. An alert is raised when the system breaks, so the team knows before a user reports it.

- **FR-24.7** (status: proposed): Staging before production: changes go to staging first, pass the checks, and only then go to production. No change is made directly to production.

## 3. Non-functional requirements (provisional — to confirm with supervisor)

- **NFR-1 — Calculation accuracy** (status: proposed): Each metric formula matches a hand-calculated value from an official filing, within a written rounding limit, for a reference set of at least 10 companies. 100% of the reference cases pass before release.

- **NFR-2 — Performance** (status: proposed): For a company whose data is already loaded, a saved report opens in 5 seconds or less. A new analysis finishes in 30 seconds or less. 90% of assistant answers, with verification, come back in 15 seconds or less, under the test conditions used in the evaluation.

- **NFR-3 — AI faithfulness** (status: proposed): On a fixed set of at least 50 questions, at least 95% of the numbers shown in assistant answers match the saved evidence. The verifier catches at least 90% of wrong figures placed in answers on purpose. The rate of unsupported claims is at least 50% lower than that of an open LLM on the same questions.

- **NFR-4 — Reliability and error handling** (status: proposed): If a provider is down, if data is invalid, or if an answer fails verification, the system shows a clear message or a fixed fallback answer. No half-finished or unchecked analysis is saved. This holds in 100% of the fault tests. Every call to an outside service has a timeout, a retry with a pause, and a safe fallback. Backups are tested by restore, and a broken release can be rolled back. Changes go to staging first, never straight to production (FR-24).

- **NFR-5 — Security** (status: proposed): Provider and LLM keys stay in server settings only. They are never sent to the browser or the mobile app. All outside traffic uses HTTPS. Each API input is checked against a typed schema. No personal user data is sent to the LLM. User passwords are stored as hashes with a pinned modern library, never as plain text. Tokens expire after a fixed time. Login attempts are rate-limited. Login events are written to an audit log. API keys follow the same rules as passwords and tokens: they are stored hashed, never in plain text, never logged, and can be revoked. The threat model is written down and checked before each release. Dependency scanning runs on every build. No secret is ever logged. Two-factor authentication is not built now (FR-23).

- **NFR-6 — Usability** (status: proposed): In the user study with 10 to 15 target users, at least 80% of the set tasks are finished with no help. Ease of use and trust are recorded with a questionnaire. The time for a first look at a company is recorded and compared with the time for the same work done by hand.

- **NFR-7 — Maintainability and testability** (status: proposed): Each formula and each rule has automatic tests, with edge cases and missing-data cases. Statement coverage of the analysis, risk and peer engines is at least 80%. The system starts from the container setup with written commands. The security test set in NFR-10 covers the OWASP basics in FR-23.

- **NFR-8 — Data-provider compliance** (status: proposed): Data loading follows the terms of each provider. For SEC EDGAR the system stays within the published limit of 10 requests per second and follows the SEC rules for automatic access.

- **NFR-9 — Cost and observability** (status: proposed): Model name and version, token use, response time and estimated cost are logged for each LLM call. Cost per analysis and cost per question are reported in the evaluation. A cost budget is fixed in FYP-I. The provider, model and budget are TBD at the time of writing.

- **NFR-10 — Account security (proposed)** (status: proposed): On a fixed set of at least 20 login/security test cases (valid and invalid login, wrong password, expired token, non-admin access, rate limit, lockout, reset link expiry), 100% pass before release. The set also covers the OWASP basics in FR-23 (injection, scripting, session safety). Provisional — to confirm with the supervisor.

## 4. Modules
M1 acquisition (O2), M2 validation and canonical model (O2), M3 metrics (O3),
M4 risk and divergence (O4), M5 peer comparison (O5), M6 evidence and reporting (O6),
M7 explanation and verification (O7), M8 assistant (O7), M9 web and mobile interface (O8),
M10 testing and evaluation (O9), M11 accounts and login (O8).

## 5. Open points
- Primary licensed price provider: TBD. Tiingo backup only. Yahoo rejected.
- LLM provider, model, cost budget: TBD. BYOK deferred.
- Charting library, TypeScript/E2E test tools: TBD.
- NFR targets: provisional, confirm with supervisor.
- 30-company / 5-sector list: proposed candidate set, unapproved.
- FR-19 open numbers: token expiry, lockout, rate limits, email verification required or
  optional, delete remove or anonymise, who creates the first Admin, hashing library pin.
- FR-20 approval and build order (later, after the backend works).
- FR-21 wording (added 2026-12-06, after discussion with the user): show to the supervisor with FR-19 and FR-20.
- FR-22 wording (added 2026-12-06, after discussion with the user): show to the supervisor with FR-19, FR-20 and FR-21. API design lives in `docs/03-design/api.md`.
- Section 3.11 wording (added 2026-12-06, after discussion with the user): development method, architecture style, folder structure and file rules — show to the supervisor with FR-19 to FR-24. Correction 2026-12-06: there is NO line-count rule. The 300-line limit was a suggestion, not a rule, and was removed. The rule is one file, one function: a file does exactly the one job its name says, and is split only when it starts a second job.
- SRS Word file heading defect: candidate company section as 3.8.
  Fixed in SRS v2 (2026-12-06): the section is now a numbered Heading 2, "3.8 Candidate Company Set for the First Version".

## 6. Formula catalogue (SRS section 3.9)

26 formulas in 8 groups (Growth 2, Profitability 6, Liquidity 2, Leverage 3,
Cash flow 3, Efficiency 3, Valuation 4, Named models 3) and 8 risk rules
(RULE-001 to RULE-008). Full detail is in `docs/04-specs/formulas.md` and
`docs/04-specs/risk-rules.md`; the SRS Word file section 3.9 says the same thing.
Sources: [3] SEC beginners' guide (verified unpaginated 2026-12-31,
sec.gov stable link + named sections, no edition/page claimed); [4] Sloan
(1996); [5] Piotroski (2000); [24] Altman (1968); [25] Graham and Dodd,
Security Analysis (1934, edition/pages blocked, none invented). Accounting
element definitions: FASB Concepts Statement No. 8, Chapter 4 (Dec 2021),
E16/E37/E61/E80/E81, verified 2026-12-31 — definitions only, not an
authoritative standard paragraph, no SRS number assigned. Detail:
`docs/methodology/formula-catalogue.md` (catalogue 1.1.0). Worked
examples use one made-up company and are labelled illustrative, not a real company.

## 6A. Risk register (SRS section 3.10)

Added to this living copy 2026-12-31 (Phase 12 sync check), expanded
2026-12-31 (Round 2): the SRS Word file v5 section 3.10 holds the top-5
risk table (Table 3.19); the full 12-risk register is
`docs/06-management/risk-register.md`. This section was missing from the
living copy before that check. The Word file wins on any conflict; the
top five below are copied from the living risk register (RISK-001 to
RISK-005), not re-derived, and no likelihood/impact number is invented.

| ID | Risk | Likelihood | Impact | Mitigation (short) | Status |
|---|---|---|---|---|---|
| RISK-001 | Price provider unconfirmed (no licensed vendor yet) | High | High | Decide the primary provider with the supervisor; Tiingo backup only; adapter lets the provider change | Open |
| RISK-002 | LLM provider/model/cost unconfirmed | High | High | Decide provider, model and cost budget; cost logged per call; deterministic fallback if the LLM is off | Open |
| RISK-003 | Data coverage and licensing (free-tier internal-use only) | Medium | Medium | Show calculated metrics/reports only, never republish raw prices; confirm licence with supervisor | Open |
| RISK-004 | Claim verifier cannot remove all errors | Medium | High | Verifier plus deterministic fallback; evaluation on the fixed question set | Open |
| RISK-005 | Educational use only; no advice | Medium | High | Not-advice notice, scope guard, assistant declines advice questions | Open |

Generator sync (AUD-042): `.src/build_srs.py` was searched for again on
2026-12-31 (repo, SRS folder `~/workspace/your_files/fyp-srs-ai-investment-analysis/`
which holds only .docx versions, and workspace depth-4 filename search) and
was not found, so AUD-042 cannot be closed from here and no generator was
edited. Do not rebuild the SRS .docx from any old generator without first
verifying it emits FR-1–FR-24 and §3.9–§3.11; if the generator is supplied,
sync it to this living copy (FR-21–FR-24, §3.9 formula catalogue, §3.10
risk register above, §3.11 method/architecture) and re-verify its output
before any rebuild. The SRS Word file itself was not edited in this pass.

## 7. Development method, architecture and code organisation (SRS section 3.11)

Added 2026-12-06, after discussion with the user. Status: proposed by the team, to
confirm with supervisor. The senior CoWorkConnect thesis names no SDLC model and no
architecture style, so none of this is taken from the seniors — it is the team's own
proposal, and the SRS section says so plainly.

- **SDLC: iterative and incremental** (SRS 3.11.1, ADR-0013). Build in small rounds;
  each round adds one working piece, it is tested, shown, and fixed before the next
  round. Bootstrap Phases 0–8 and the build steps are the rounds; Gates 0/1/2 are the
  checks. Waterfall is not used (testing only at the end does not fit late supervisor
  decisions, an undecided price provider, or a prototype needed this semester).
- **Architecture: modular monolith** (SRS 3.11.2, ADR-0014). One backend, one
  database, strict modules M1–M11, each with its own public API (FR-22). No
  microservices (eleven services and databases are more than a four-student team can
  carry; a module can split out later through its API if ever needed).
- **Folders: by feature, by module** (SRS 3.11.3, ADR-0014). Top level by platform
  (backend, frontend, mobile, docs, specs, infra). Backend by module, one folder per
  module; shared things only in `core/` and `contracts/`; tests by type. Frontend and
  mobile organise by feature when screens grow.
- **Files: one file, one job** (SRS 3.11.4, `docs/03-design/coding-standards.md`).
  Meaningful names; one file, one function — no limit on lines, a file splits only
  when it starts a second job;
  no `utils/` or `misc/` folders; every file starts with a short comment saying what
  it does. The exact naming cases and the per-module file list live in
  `docs/03-design/coding-standards.md`, not in the SRS.
