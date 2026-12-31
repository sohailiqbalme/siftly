# m10_evaluation — NFR-5 security checklist, verified against the code (R-05).
#
# Every item is checked, not asserted. Where the code does not do
# something the NFR asks for, the test records it as an open finding
# (printed in the EVAL-RESULT line and in the evaluation report), not
# hidden: API-key revocation has no endpoint (helpers only), and
# production HTTPS/TLS termination is not configured in the repo
# (AUTH_COOKIE_SECURE defaults to false for local HTTP dev; the
# production value is deployment config).
#
# Items already covered in depth by the NFR-10 suite (TC-SEC-01–23)
# are cited there, not duplicated here: token expiry, login rate
# limiting, lockout, the audit log, injection, scripting, session
# safety.

import re
from dataclasses import fields
from pathlib import Path

import pytest
from sqlalchemy import text

from app.contracts.assistant import LlmCallRecord
from app.core.security import generate_api_key, hash_api_key, verify_api_key
from app.modules.m1_acquisition.adapters.sec_edgar_client import (
    SEC_COMPANY_FACTS_URL_TEMPLATE,
    SEC_DIRECTORY_URL,
    SEC_SUBMISSIONS_URL_TEMPLATE,
)
from app.modules.m7_explain_verify.adapters.fake_llm_adapter import FakeLlmAdapter
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmAdapter, LlmDraft, LlmPrompt
from app.modules.m7_explain_verify.api import explain_report
from app.modules.m11_accounts.domain.password_hasher import (
    hash_password,
    verify_password,
)
from tests.evaluation.evaluation_env import (
    EVAL_USER_EMAIL,
    EVAL_USER_PASSWORD,
    EvaluationEnv,
)

pytestmark = [pytest.mark.evaluation, pytest.mark.integration]

REPO_DIR = Path(__file__).resolve().parents[3]


class RecordingAdapter:
    """Wrap the fake adapter and keep the prompts it receives (NFR-5 proof)."""

    model_name = FakeLlmAdapter.model_name
    model_version = FakeLlmAdapter.model_version

    def __init__(self) -> None:
        self.prompts: list[LlmPrompt] = []
        self._inner = FakeLlmAdapter()

    def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
        """Record the prompt, then answer exactly like the fake adapter."""
        self.prompts.append(prompt)
        return self._inner.explain(prompt, deadline_seconds)

    def describe_call(
        self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
    ) -> LlmCallRecord:
        """Delegate the call record to the fake adapter."""
        return self._inner.describe_call(prompt, draft, response_ms)


assert isinstance(RecordingAdapter(), LlmAdapter)


def _source_files(*roots: str, suffixes: tuple[str, ...]) -> list[Path]:
    """Source files under the repo roots (no node_modules, no dist)."""
    found: list[Path] = []
    for root in roots:
        for path in (REPO_DIR / root).rglob("*"):
            if path.is_file() and path.suffix in suffixes and "node_modules" not in path.parts:
                found.append(path)
    return found


def test_nfr5_keys_server_side_only() -> None:
    """NFR-5: no key material reaches the browser, the mobile app or the API."""
    hits: list[str] = []
    for path in _source_files(
        "frontend/src",
        "mobile/src",
        "packages/i18n/src",
        "packages/api-types/src",
        suffixes=(".ts", ".tsx", ".js", ".json"),
    ):
        if path.name == "generated.ts":
            # Generated API types legitimately name the user api-key
            # endpoints/schemas (D59); provider key names are asserted
            # absent from the OpenAPI source below.
            continue
        text_content = path.read_text(encoding="utf-8")
        # The bilingual error label for the backend invalid_api_key code
        # is user-facing wording, not key material; exempt only that
        # exact i18n key name, nothing else.
        text_content = text_content.replace('"invalid_api_key":', '"" :')
        # The mobile deep-link guard names credential query parameters in
        # a denylist so links carrying them are rejected; parameter names
        # in that exact denylist (and its test URL) are not key material.
        text_content = text_content.replace('"api_key", "apikey"', '""')
        text_content = re.sub(r"\?api_key=[^\" ]+", "", text_content)
        # User API-key management (FR-22.4) legitimately names the
        # endpoint, its metadata types, the one-time response field and
        # its i18n labels in clients -- the user's own key management
        # surface, not provider key material. Exempt only those exact
        # tokens; any other api-key naming still fails.
        for token in (
            "/api/v1/auth/api-keys",
            "ApiKeyMetadata",
            "ApiKeysPanel",
            "listApiKeys",
            "createApiKey",
            "revokeApiKey",
            "api_key:",
            "res.api_key",
            "apiKeysHeading",
            "apiKeysNote",
            "apiKeyName",
            "apiKeyCreate",
            "apiKeyCreated",
            "apiKeyRevoke",
            "apiKeyRevoked",
            "apiKeyActive",
            "apiKeysEmpty",
            "apiKeysError",
            "apiKeyPrefix",
            "apiKeyCreatedOn",
            "API keys",
            "API key",
            "apiKey:",
            ".apiKey",
            "api-keys",
        ):
            text_content = text_content.replace(token, "")
        if re.search(r"api[_-]?key|llm[_-]?api[_-]?key", text_content, re.IGNORECASE):
            hits.append(str(path))
    assert hits == [], f"key material referenced outside the backend: {hits}"
    backend_hits = [
        str(path)
        for path in _source_files("backend/app", suffixes=(".py",))
        if "llm_api_key" in path.read_text(encoding="utf-8")
    ]
    # Legacy LLM_* settings were removed (2026-12-12 audit fix): the
    # provider keys are gemini_api_key / groq_api_key (SecretStr in
    # core/config.py), so the old llm_api_key name must appear nowhere
    # in the backend — a hit would mean a resurrected legacy field.
    assert backend_hits == [], backend_hits
    openapi_text = (REPO_DIR / "backend/openapi.json").read_text(encoding="utf-8")
    # Provider key names must never reach the API schema. User API-key
    # management endpoints (FR-22.4, D59 closed 2026-12-22) are present
    # by design and expose no key material beyond the one-time issue.
    for provider_key in ("gemini_api_key", "groq_api_key", "llm_api_key"):
        assert provider_key not in openapi_text
    assert "/api/v1/auth/api-keys" in openapi_text
    print(
        "\nEVAL-RESULT nfr5 keys_server_side_only: pass "
        "(provider keys server-side only; no legacy llm_api_key; "
        "user api-key endpoints present, no key material in schema)"
    )


def test_nfr5_outside_traffic_uses_https() -> None:
    """NFR-5: every outside service URL the code calls is HTTPS."""
    for url in (
        SEC_DIRECTORY_URL,
        SEC_SUBMISSIONS_URL_TEMPLATE,
        SEC_COMPANY_FACTS_URL_TEMPLATE,
    ):
        assert url.startswith("https://"), url
    fake_adapter_source = (
        REPO_DIR / "backend/app/modules/m7_explain_verify/adapters/fake_llm_adapter.py"
    ).read_text(encoding="utf-8")
    assert "httpx" not in fake_adapter_source
    print(
        "\nEVAL-RESULT nfr5 outside_traffic_https: pass (SEC EDGAR URLs are HTTPS;"
        " fake LLM makes no calls)"
    )


def test_nfr5_typed_schemas_reject_bad_input(eval_env: EvaluationEnv) -> None:
    """NFR-5: each API input is checked against a typed schema (422, never a crash)."""
    extra_field = eval_env.client.post(
        "/api/v1/auth/register",
        json={
            "name": "Mallory",
            "email": "mallory@example.com",
            "password": "Password123",
            "role": "Admin",
        },
    )
    assert extra_field.status_code == 422
    wrong_type = eval_env.client.post(
        "/api/v1/auth/register",
        json={"name": "Mallory", "email": "not-an-email", "password": "Password123"},
    )
    assert wrong_type.status_code == 422
    print("\nEVAL-RESULT nfr5 typed_schemas: pass (extra field and bad email both 422)")


def test_nfr5_no_personal_data_reaches_the_llm(eval_env: EvaluationEnv) -> None:
    """NFR-5: the LLM prompt carries verified numbers + the question — no user data.

    Proved from the call path, not by assertion: a recording adapter
    captures the exact prompt `explain_report` sends, and the prompt has
    no field that could hold user identity (its fields are subject,
    question, evidence, findings, language, evidence_context and
    required deterministic correction notes only).
    """
    # language = explicit en/ur selection; evidence_context aligns by
    # index with evidence. Neither can hold user identity.
    assert {item.name for item in fields(LlmPrompt)} == {
        "subject",
        "question",
        "evidence",
        "findings",
        "language",
        "evidence_context",
        "required_notes",  # deterministic corrections, never user data
    }
    adapter = RecordingAdapter()
    with eval_env.session_factory() as db:
        explain_report(db, eval_env.company_id("aapl"), adapter=adapter)
    assert 1 <= len(adapter.prompts) <= 3  # bounded regeneration
    prompt_json = str(adapter.prompts)
    assert eval_env.user.email not in prompt_json
    assert eval_env.user.name not in prompt_json
    assert eval_env.user.id not in prompt_json
    print(
        "\nEVAL-RESULT nfr5 no_personal_data_to_llm: pass (prompt fields are"
        " subject/question/evidence/findings/language/evidence_context only)"
    )


def test_nfr5_passwords_hashed_with_the_pinned_library() -> None:
    """NFR-5: passwords are Argon2id hashes (ADR-0015), never plain text."""
    hashed = hash_password("Test-Password-1234")
    assert hashed.startswith("$argon2id$")
    assert "Test-Password-1234" not in hashed
    assert verify_password("Test-Password-1234", hashed) is True
    assert verify_password("Wrong-Password-1234", hashed) is False
    print("\nEVAL-RESULT nfr5 passwords_hashed_argon2id: pass")


def test_nfr5_login_writes_an_audit_log_and_uses_a_httponly_cookie(
    eval_env: EvaluationEnv,
) -> None:
    """NFR-5: login events go to the audit log; the session cookie is HttpOnly."""
    login = eval_env.client.post(
        "/api/v1/auth/login",
        json={"email": EVAL_USER_EMAIL, "password": EVAL_USER_PASSWORD},
    )
    assert login.status_code == 200
    assert "HttpOnly" in login.headers["set-cookie"]
    assert "SameSite=lax" in login.headers["set-cookie"]
    with eval_env.session_factory() as db:
        count = int(
            db.execute(text("SELECT COUNT(*) FROM login_audit WHERE event = 'login'")).scalar_one()
        )
    assert count >= 1
    print(f"\nEVAL-RESULT nfr5 audit_log_and_cookie: pass ({count} login event(s) in login_audit)")


def test_nfr5_api_key_rules_and_endpoints() -> None:
    """NFR-5: API keys hash/verify; issue/list/revoke endpoints exist (D59 closed).

    Endpoint behaviour (ownership, one-time plaintext, revocation,
    header-only) is covered by tests/integration/test_m11_api_keys_flow.py.
    """
    raw_key = generate_api_key()
    hashed = hash_api_key(raw_key)
    assert raw_key != hashed
    assert verify_api_key(raw_key, hashed) is True
    assert verify_api_key(raw_key + "x", hashed) is False
    router_hits = [
        str(path)
        for path in _source_files("backend/app/modules", suffixes=(".py",))
        if path.name == "router.py" and "api_key" in path.read_text(encoding="utf-8")
    ]
    assert len(router_hits) == 1 and router_hits[0].endswith("m11_accounts/router.py"), (
        f"api-key endpoints must live in M11 only: {router_hits}"
    )
    print(
        "\nEVAL-RESULT nfr5 api_keys: pass — hash/verify pass, "
        "issue/list/revoke endpoints in M11 (D59 closed)"
    )


def test_nfr5_threat_model_and_dependency_scanning_are_in_place() -> None:
    """NFR-5: the threat model is written down; scans run on every build."""
    doc = (REPO_DIR / "docs/05-quality/security-privacy.md").read_text(encoding="utf-8")
    for actor in (
        "tries to log in as another user",
        "steals or guesses an API key",
        "reads or changes the database",
        "trick the assistant",
        "broken or changed outside service",
    ):
        assert actor in doc, actor
    ci = (REPO_DIR / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "uvx pip-audit" in ci
    assert "npm audit --audit-level=high" in ci
    assert "gitleaks/gitleaks-action" in ci
    assert "token storage choice" not in doc, (
        "security-privacy.md still says token storage is undecided"
    )
    assert "Token storage is decided" in doc
    env_example = (REPO_DIR / ".env.example").read_text(encoding="utf-8")
    for key in ("DATABASE_URL", "POSTGRES_PASSWORD", "SEC_USER_AGENT"):
        line = next(item for item in env_example.splitlines() if item.startswith(key + "="))
        assert "fake" in line.lower(), line
    # Provider keys ship empty in .env.example (missing key = fail
    # closed); a non-empty example value would be a committed secret
    # shape. The legacy LLM_API_KEY field must not come back.
    assert "LLM_API_KEY" not in env_example
    for key in (
        "TWELVE_DATA_API_KEY",
        "MASSIVE_API_KEY",
        "BLS_API_KEY",
        "BEA_API_KEY",
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
    ):
        line = next(item for item in env_example.splitlines() if item.startswith(key + "="))
        assert line == key + "=", line
    print(
        "\nEVAL-RESULT nfr5 threat_model_and_scans: pass "
        "(5 threat actors in security-privacy.md; pip-audit + npm audit + gitleaks in CI; "
        ".env.example values are fake)"
    )
