---
id: DOC-SRS
title: Software Requirements Specification
version: 0.1
status: draft
owner: TODO
last_updated: 2026-12-06
---

# Software Requirements Specification (living copy)

> This file is a living copy of the SRS Word file in `docs/source/`
> (`fyp-srs-ai-investment-analysis.docx`, Chapters 1–3). If this file and the Word file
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

## 3. Non-functional requirements (provisional — to confirm with supervisor)

- **NFR-1 — Calculation accuracy** (status: proposed): Each metric formula matches a hand-calculated value from an official filing, within a written rounding limit, for a reference set of at least 10 companies. 100% of the reference cases pass before release.

- **NFR-2 — Performance** (status: proposed): For a company whose data is already loaded, a saved report opens in 5 seconds or less. A new analysis finishes in 30 seconds or less. 90% of assistant answers, with verification, come back in 15 seconds or less, under the test conditions used in the evaluation.

- **NFR-3 — AI faithfulness** (status: proposed): On a fixed set of at least 50 questions, at least 95% of the numbers shown in assistant answers match the saved evidence. The verifier catches at least 90% of wrong figures placed in answers on purpose. The rate of unsupported claims is at least 50% lower than that of an open LLM on the same questions.

- **NFR-4 — Reliability and error handling** (status: proposed): If a provider is down, if data is invalid, or if an answer fails verification, the system shows a clear message or a fixed fallback answer. No half-finished or unchecked analysis is saved. This holds in 100% of the fault tests.

- **NFR-5 — Security** (status: proposed): Provider and LLM keys stay in server settings only. They are never sent to the browser or the mobile app. All outside traffic uses HTTPS. Each API input is checked against a typed schema. No personal user data is sent to the LLM. User passwords are stored as hashes with a pinned modern library, never as plain text. Tokens expire after a fixed time. Login attempts are rate-limited. Login events are written to an audit log.

- **NFR-6 — Usability** (status: proposed): In the user study with 10 to 15 target users, at least 80% of the set tasks are finished with no help. Ease of use and trust are recorded with a questionnaire. The time for a first look at a company is recorded and compared with the time for the same work done by hand.

- **NFR-7 — Maintainability and testability** (status: proposed): Each formula and each rule has automatic tests, with edge cases and missing-data cases. Statement coverage of the analysis, risk and peer engines is at least 80%. The system starts from the container setup with written commands.

- **NFR-8 — Data-provider compliance** (status: proposed): Data loading follows the terms of each provider. For SEC EDGAR the system stays within the published limit of 10 requests per second and follows the SEC rules for automatic access.

- **NFR-9 — Cost and observability** (status: proposed): Model name and version, token use, response time and estimated cost are logged for each LLM call. Cost per analysis and cost per question are reported in the evaluation. A cost budget is fixed in FYP-I. The provider, model and budget are TBD at the time of writing.

- **NFR-10 — Account security (proposed)** (status: proposed): On a fixed set of at least 20 login/security test cases (valid and invalid login, wrong password, expired token, non-admin access, rate limit, lockout, reset link expiry), 100% pass before release. Provisional — to confirm with the supervisor.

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
- SRS Word file heading defect: candidate company section as 3.8.
  `TODO(owner): fix heading to 3.8 in the SRS Word file, or confirm with supervisor.`
