"""Typed settings from environment variables and YAML domain config loader."""

import copy
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import yaml
from pydantic import Field, SecretStr, field_validator, model_validator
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
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    sec_user_agent: str = "FYP-F-23-020 contact-fake@example.com"
    # SEC fair-access ceiling is 10 req/s; a higher configured value is refused.
    sec_rate_limit_per_second: int = Field(default=10, ge=1, le=10)
    # Free providers (Sohail 2026-12-12): keys optional; missing key =
    # fail closed / deterministic fallback, never invented data.
    # SecretStr so a key never prints in reprs, logs or settings dumps;
    # call sites read it via .get_secret_value() only where needed.
    price_provider: str = ""  # "" = use config/providers.yaml; none | twelve_data | massive
    twelve_data_api_key: SecretStr = SecretStr("")
    massive_api_key: SecretStr = SecretStr("")
    bls_api_key: SecretStr = SecretStr("")
    bea_api_key: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    local_server_api_key: SecretStr = SecretStr("")
    # LLM selection/models live in config/providers.yaml only; there are no
    # legacy LLM_* env fields (removed 2026-12-12 audit fix).
    session_expire_minutes: int = Field(default=60, ge=1, le=10080)  # TODO(supervisor)
    password_reset_expire_minutes: int = Field(default=30, ge=1, le=1440)  # TODO(supervisor)
    email_verification_expire_minutes: int = Field(default=30, ge=1, le=1440)  # TODO(supervisor)
    password_reset_from_email: str = "no-reply-fake@example.com"
    auth_cookie_name: str = Field(default="siftly_session", min_length=1, max_length=128)
    auth_cookie_secure: bool = False  # Set True in production over HTTPS
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    auth_require_verified_email: bool = False  # TODO(supervisor): D4 default OFF
    auth_dev_log_links: bool = False  # Explicit local dev opt-in only; never enable in prod
    frontend_url: str = "http://localhost:5173"
    backend_host: str = "127.0.0.1"
    backend_port: int = Field(default=8000, ge=1, le=65535)
    config_dir: Path = DEFAULT_CONFIG_DIR

    @field_validator("price_provider", mode="before")
    @classmethod
    def _normalize_price_provider(cls, value: object) -> object:
        """Blank PRICE_PROVIDER means "use config/providers.yaml" (precedence rule)."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("frontend_url")
    @classmethod
    def _frontend_url_shape(cls, value: str) -> str:
        """Frontend URL must be an absolute http(s) URL without credentials."""
        parsed = urlparse(value.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("frontend_url must be an absolute http(s) URL")
        if parsed.username or parsed.password:
            raise ValueError("frontend_url must not contain credentials")
        return value.strip().rstrip("/")

    @field_validator("database_url")
    @classmethod
    def _database_url_shape(cls, value: str) -> str:
        """Database URL must name a scheme and a database, never be blank."""
        clean = value.strip()
        parsed = urlparse(clean)
        if not parsed.scheme or not parsed.path.strip("/"):
            raise ValueError("database_url must be a URL naming a database")
        return clean

    @model_validator(mode="after")
    def _require_secure_cookie_for_samesite_none(self) -> "Settings":
        """Refuse SameSite=None without the Secure flag (browsers reject it).

        Applies in every environment: a SameSite=None cookie without Secure
        is dropped by browsers, so allowing the combination would silently
        break cookie auth. The Origin CSRF guard lives in app.main; no
        CSRF token is added here.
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


class _StrictYamlLoader(yaml.SafeLoader):
    """SafeLoader that refuses duplicate mapping keys instead of last-wins."""


def _construct_mapping_no_duplicates(
    loader: _StrictYamlLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise yaml.YAMLError(f"duplicate key in domain config: {key!r}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_StrictYamlLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping_no_duplicates
)


# Parsed YAML domain configs, cached once per process: { (config_dir, filename): parsed mapping }.
_domain_config_cache: dict[tuple[Path, str], dict[str, Any]] = {}


def load_domain_config(filename: str, config_dir: Path | None = None) -> dict[str, Any]:
    """Load a YAML config file from `config/` as a dictionary (cached per process).

    The returned mapping is a deep copy: callers may mutate nested values
    without corrupting the cached copy other callers receive.
    """
    if Path(filename).name != filename or not filename.endswith((".yaml", ".yml")):
        raise ValueError(f"Domain config filename must be a plain YAML name: {filename!r}")
    base_dir = config_dir if config_dir is not None else settings.config_dir
    cache_key = (base_dir, filename)
    cached = _domain_config_cache.get(cache_key)
    if cached is not None:
        return copy.deepcopy(cached)
    target = base_dir / filename
    if not target.exists():
        raise FileNotFoundError(f"Domain config file not found: {target}")
    try:
        loaded = yaml.load(target.read_text(encoding="utf-8"), Loader=_StrictYamlLoader)
    except yaml.YAMLError as exc:
        # Malformed YAML fails closed as ValueError so callers can turn it
        # into "Not available" instead of crashing or resurrecting defaults.
        raise ValueError(f"Domain config {filename} is not valid YAML") from exc
    if loaded is None:
        result: dict[str, Any] = {}
    elif not isinstance(loaded, dict):
        raise ValueError(f"Domain config {filename} must be a YAML mapping")
    else:
        result = dict(loaded)
    _domain_config_cache[cache_key] = result
    return copy.deepcopy(result)


def rate_limit_from_config(
    section: str, *, default_max_requests: int, default_window_seconds: float = 60.0
) -> tuple[int, float]:
    """(max_requests, window_seconds) for `section` in rate_limits.yaml.

    Provisional limits live in config (rule 10), but a missing or
    malformed section must never disable limiting: fall back to the
    caller's provisional defaults instead of raising or returning an
    unbounded limit.
    """
    try:
        raw = load_domain_config("rate_limits.yaml").get(section)
    except (OSError, ValueError):
        return default_max_requests, default_window_seconds
    if not isinstance(raw, dict):
        return default_max_requests, default_window_seconds
    max_requests = raw.get("max_requests")
    window_seconds = raw.get("window_seconds")
    if (
        isinstance(max_requests, bool)
        or not isinstance(max_requests, int)
        or max_requests <= 0
        or isinstance(window_seconds, bool)
        or not isinstance(window_seconds, int | float)
        or window_seconds <= 0
    ):
        return default_max_requests, default_window_seconds
    return max_requests, float(window_seconds)


def request_body_limits_from_config(
    *, default_max_bytes: int = 1_048_576, default_voice_max_bytes: int = 8_388_608
) -> tuple[int, int]:
    """(max_bytes, voice_max_bytes) from the `request_body` config section.

    Same fail-closed rule as `rate_limit_from_config`: a missing or
    malformed section falls back to the provisional defaults, never to
    an unbounded body. The voice cap is higher because voice endpoints
    carry base64 audio (schema cap ~7 MB, D75).
    """
    try:
        raw = load_domain_config("rate_limits.yaml").get("request_body")
    except (OSError, ValueError):
        return default_max_bytes, default_voice_max_bytes
    if not isinstance(raw, dict):
        return default_max_bytes, default_voice_max_bytes

    def _positive_int(value: object, default: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            return default
        return value

    return (
        _positive_int(raw.get("max_bytes"), default_max_bytes),
        _positive_int(raw.get("voice_max_bytes"), default_voice_max_bytes),
    )


settings = Settings()
