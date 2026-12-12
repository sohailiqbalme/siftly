"""Typed settings from environment variables and YAML domain config loader."""

import copy
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_DIR = REPO_ROOT / "config"

# Substrings that mark a value as a fake placeholder, never a real secret.
# Checked only in production (see the model_validator on Settings below).
_PLACEHOLDER_MARKER = "fake"


class Settings(BaseSettings):
    """Backend settings. Fake defaults allow startup without `.env`; real values live in `.env`."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "production"] = "development"
    database_url: str = "postgresql://fyp_user:fake_password@localhost:5432/fyp_db"
    log_level: str = "INFO"
    sec_user_agent: str = "FYP-F-23-020 contact-fake@example.com"
    sec_rate_limit_per_second: int = 10
    # Free providers (Sohail 2026-12-12): keys optional; missing key =
    # fail closed / deterministic fallback, never invented data.
    price_provider: str = ""  # "" = use config/providers.yaml; none | twelve_data | massive
    twelve_data_api_key: str = ""
    massive_api_key: str = ""
    bls_api_key: str = ""
    bea_api_key: str = ""
    gemini_api_key: str = ""
    groq_api_key: str = ""
    # Legacy LLM fields kept for compatibility; selection is config/providers.yaml.
    llm_provider: str = "fake-provider-tbd"
    llm_model: str = "fake-model-tbd"
    llm_api_key: str = "fake_api_key_replace_me"
    llm_cost_budget_tbd: str = "fake-budget-tbd"
    session_expire_minutes: int = 60  # TODO(supervisor): provisional default
    password_reset_expire_minutes: int = 30  # TODO(supervisor): provisional default
    email_verification_expire_minutes: int = 30  # TODO(supervisor): provisional default
    password_reset_from_email: str = "no-reply-fake@example.com"
    auth_cookie_name: str = "siftly_session"
    auth_cookie_secure: bool = False  # Set True in production over HTTPS
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    auth_require_verified_email: bool = False  # TODO(supervisor): D4 default OFF
    auth_dev_log_links: bool = False  # Explicit local dev opt-in only; never enable in prod
    frontend_url: str = "http://localhost:5173"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    config_dir: Path = DEFAULT_CONFIG_DIR

    @model_validator(mode="after")
    def _require_secure_cookie_for_samesite_none(self) -> "Settings":
        """Refuse SameSite=None without the Secure flag (browsers reject it).

        Applies in every environment: a SameSite=None cookie without Secure
        is dropped by browsers, so allowing the combination would silently
        break cookie auth. No Origin/Referer check or CSRF token is added
        here (recorded as a decision item).
        """
        if self.auth_cookie_samesite == "none" and not self.auth_cookie_secure:
            raise ValueError(
                "auth_cookie_samesite='none' requires auth_cookie_secure=True: "
                "browsers reject a SameSite=None cookie without the Secure flag."
            )
        return self

    @model_validator(mode="after")
    def _reject_placeholder_secrets_in_production(self) -> "Settings":
        """Refuse startup in production while any secret still holds a fake value.

        Development behaviour is unchanged: fake defaults still start the app
        locally. In production the same fakes would mean the app runs against a
        non-existent database, a fake SEC contact, or no real LLM key, so
        startup fails loudly instead of silently running on placeholders.
        """
        if self.app_env != "production":
            return self
        # LLM/provider keys are NOT required: free providers are
        # optional and missing keys fail closed honestly.
        placeholders = [
            name
            for name in (
                "database_url",
                "sec_user_agent",
                "password_reset_from_email",
            )
            if _PLACEHOLDER_MARKER in getattr(self, name).lower()
        ]
        if placeholders:
            raise ValueError(
                "Refusing to start in production with placeholder values for: "
                + ", ".join(placeholders)
                + ". Set real values in .env (see .env.example)."
            )
        if not self.auth_cookie_secure:
            raise ValueError(
                "Refusing to start in production with auth_cookie_secure=False: "
                "session cookies must be Secure over HTTPS in production. "
                "Set AUTH_COOKIE_SECURE=true in .env (see .env.example)."
            )
        return self


# Parsed YAML domain configs, cached once per process: { (config_dir, filename): parsed mapping }.
_domain_config_cache: dict[tuple[Path, str], dict[str, Any]] = {}


def load_domain_config(filename: str, config_dir: Path | None = None) -> dict[str, Any]:
    """Load a YAML config file from `config/` as a dictionary (cached per process).

    The returned mapping is a deep copy: callers may mutate nested values
    without corrupting the cached copy other callers receive.
    """
    base_dir = config_dir if config_dir is not None else settings.config_dir
    cache_key = (base_dir, filename)
    cached = _domain_config_cache.get(cache_key)
    if cached is not None:
        return copy.deepcopy(cached)
    target = base_dir / filename
    if not target.exists():
        raise FileNotFoundError(f"Domain config file not found: {target}")
    loaded = yaml.safe_load(target.read_text(encoding="utf-8"))
    if loaded is None:
        result: dict[str, Any] = {}
    elif not isinstance(loaded, dict):
        raise ValueError(f"Domain config {filename} must be a YAML mapping")
    else:
        result = dict(loaded)
    _domain_config_cache[cache_key] = result
    return copy.deepcopy(result)


settings = Settings()
