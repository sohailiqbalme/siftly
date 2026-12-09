# m10_evaluation — the NFR-10 case inventory (R-10).
#
# One file, one job: the fixed case set, nothing else. The 23 cases
# (TC-SEC-01–23) already exist as the M11 security suite
# (`backend/tests/security/test_m11_security_nfr10.py`); this file maps
# every case the SRS requires to the test that already covers it, so the
# evaluation reuses the suite instead of duplicating it. No new cases
# were needed — every required category was already covered.
#
# Required categories (SRS NFR-10): valid login, invalid login, wrong
# password, expired token, non-admin access, rate limit, lockout, reset
# link expiry — plus the OWASP basics in FR-23 (injection, scripting,
# session safety).

from dataclasses import dataclass


@dataclass(frozen=True)
class Nfr10Case:
    """One NFR-10 case: id, requirement it proves, covering M11 test."""

    case_id: str
    requirement: str
    covering_test: str


CASES: tuple[Nfr10Case, ...] = (
    Nfr10Case(
        "TC-SEC-01",
        "password stored as Argon2id hash, never plain text",
        "test_sec_01_02_password_hashed_argon2id_never_logged_or_returned",
    ),
    Nfr10Case(
        "TC-SEC-02",
        "password never returned in a response or written to logs",
        "test_sec_01_02_password_hashed_argon2id_never_logged_or_returned",
    ),
    Nfr10Case(
        "TC-SEC-03",
        "session stored as a hash only, never the raw token",
        "test_sec_03_04_05_06_07_08_09_session_cookie_lifecycle_and_hardening",
    ),
    Nfr10Case(
        "TC-SEC-04",
        "session cookie is HttpOnly",
        "test_sec_03_04_05_06_07_08_09_session_cookie_lifecycle_and_hardening",
    ),
    Nfr10Case(
        "TC-SEC-05",
        "session cookie has a SameSite policy",
        "test_sec_03_04_05_06_07_08_09_session_cookie_lifecycle_and_hardening",
    ),
    Nfr10Case(
        "TC-SEC-06",
        "valid login rotates the token and invalidates the old one",
        "test_sec_03_04_05_06_07_08_09_session_cookie_lifecycle_and_hardening",
    ),
    Nfr10Case(
        "TC-SEC-07",
        "logout invalidates the session server-side",
        "test_sec_03_04_05_06_07_08_09_session_cookie_lifecycle_and_hardening",
    ),
    Nfr10Case(
        "TC-SEC-08",
        "expired token: an expired session token is rejected",
        "test_sec_03_04_05_06_07_08_09_session_cookie_lifecycle_and_hardening",
    ),
    Nfr10Case(
        "TC-SEC-09",
        "session safety: a token in the query string is never accepted",
        "test_sec_03_04_05_06_07_08_09_session_cookie_lifecycle_and_hardening",
    ),
    Nfr10Case(
        "TC-SEC-10",
        "invalid login: unknown email fails with a generic error",
        "test_sec_10_11_12_13_wrong_creds_lockout_and_login_rate_limit",
    ),
    Nfr10Case(
        "TC-SEC-11",
        "wrong password: same generic error as an unknown email",
        "test_sec_10_11_12_13_wrong_creds_lockout_and_login_rate_limit",
    ),
    Nfr10Case(
        "TC-SEC-12",
        "lockout: 5 failed logins lock the account",
        "test_sec_10_11_12_13_wrong_creds_lockout_and_login_rate_limit",
    ),
    Nfr10Case(
        "TC-SEC-13",
        "rate limit: the 11th login request in the window is 429",
        "test_sec_10_11_12_13_wrong_creds_lockout_and_login_rate_limit",
    ),
    Nfr10Case(
        "TC-SEC-14",
        "reset enumeration: unknown and known emails get the same reply",
        "test_sec_14_15_16_17_18_reset_and_verification_token_security",
    ),
    Nfr10Case(
        "TC-SEC-15",
        "rate limit: password-reset requests are limited per IP",
        "test_sec_14_15_16_17_18_reset_and_verification_token_security",
    ),
    Nfr10Case(
        "TC-SEC-16",
        "reset link single use: a used reset token fails on replay",
        "test_sec_14_15_16_17_18_reset_and_verification_token_security",
    ),
    Nfr10Case(
        "TC-SEC-17",
        "reset link expiry: an expired reset token is rejected",
        "test_sec_14_15_16_17_18_reset_and_verification_token_security",
    ),
    Nfr10Case(
        "TC-SEC-18",
        "verification token single use",
        "test_sec_14_15_16_17_18_reset_and_verification_token_security",
    ),
    Nfr10Case(
        "TC-SEC-19",
        "privilege escalation: role cannot be raised via PATCH /me",
        "test_sec_19_20_21_22_23_rbac_injection_disable_and_audit",
    ),
    Nfr10Case(
        "TC-SEC-20",
        "non-admin access: a non-admin gets 403 on admin endpoints",
        "test_sec_19_20_21_22_23_rbac_injection_disable_and_audit",
    ),
    Nfr10Case(
        "TC-SEC-21",
        "admin disable revokes the user's active session at once",
        "test_sec_19_20_21_22_23_rbac_injection_disable_and_audit",
    ),
    Nfr10Case(
        "TC-SEC-22",
        "injection: a SQL-injection payload in the email is rejected (422)",
        "test_sec_19_20_21_22_23_rbac_injection_disable_and_audit",
    ),
    Nfr10Case(
        "TC-SEC-23",
        "audit log: lifecycle events are recorded without personal data",
        "test_sec_19_20_21_22_23_rbac_injection_disable_and_audit",
    ),
)

# The OWASP scripting case lives inside the same test function as the
# injection case (TC-SEC-22b in the test file: an XSS payload in the bio
# is JSON-encoded, never HTML). It is listed here so the mapping is
# complete; the measurement test checks the test file mentions it.
SCRIPTING_CASE = "TC-SEC-22b"
