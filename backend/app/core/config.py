"""Typed settings from environment variables and YAML domain config loader."""

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_DIR = REPO_ROOT / "config"


class Settings(BaseSettings):
    """Backend settings. Fake defaults allow startup without `.env`; real values live in `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql://fyp_user:fake_password@localhost:5432/fyp_db"
    supabase_url: str = "https://fake-project.supabase.co"
    supabase_anon_key: str = "fake_anon_key_replace_me"
    log_level: str = "INFO"
    sec_user_agent: str = "FYP-F-23-020 contact-fake@example.com"
    sec_rate_limit_per_second: int = 10
    llm_provider: str = "fake-provider-tbd"
    llm_model: str = "fake-model-tbd"
    llm_api_key: str = "fake_api_key_replace_me"
    llm_cost_budget_tbd: str = "fake-budget-tbd"
    jwt_secret: str = "fake_jwt_secret_replace_me"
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


def load_domain_config(filename: str, config_dir: Path | None = None) -> dict[str, Any]:
    """Load a YAML config file from `config/` as a dictionary."""
    base_dir = config_dir if config_dir is not None else settings.config_dir
    target = base_dir / filename
    if not target.exists():
        raise FileNotFoundError(f"Domain config file not found: {target}")
    loaded = yaml.safe_load(target.read_text(encoding="utf-8"))
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ValueError(f"Domain config {filename} must be a YAML mapping")
    return dict(loaded)


settings = Settings()
