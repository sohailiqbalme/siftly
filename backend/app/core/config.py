"""Typed settings, from environment variables. One place, validated at start.

No secrets here. Real values live in `.env` (never committed). See `.env.example`.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings for the backend. Every field has a fake default so the app can
    start without a `.env` file. Real values are supplied in `.env` only."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "postgresql://fyp:fyp@localhost:5432/fyp"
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
    session_expire_minutes: int = 60
    password_reset_expire_minutes: int = 30
    password_reset_from_email: str = "no-reply-fake@example.com"
    frontend_url: str = "http://localhost:5173"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000


settings = Settings()
