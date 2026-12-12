"""Unit tests for core.config settings and extra env-var handling."""

from pathlib import Path

import pytest

from app.core.config import Settings, load_domain_config

pytestmark = pytest.mark.unit


def test_settings_ignores_extra_env_vars_such_as_postgres_password(tmp_path: Path) -> None:
    """Settings startup succeeds when `.env` has extra keys like POSTGRES_PASSWORD."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "POSTGRES_PASSWORD=fake_password\nLOG_LEVEL=DEBUG\n",
        encoding="utf-8",
    )
    loaded = Settings(_env_file=env_file)  # type: ignore[call-arg]
    assert loaded.log_level == "DEBUG"
    assert loaded.database_url == "postgresql://fyp_user:fake_password@localhost:5432/fyp_db"


def test_load_domain_config_error_branches(tmp_path: Path) -> None:
    """T26: missing file -> FileNotFoundError; empty file -> {}; list YAML -> ValueError."""
    with pytest.raises(FileNotFoundError):
        load_domain_config("does-not-exist.yaml", config_dir=tmp_path)

    empty_file = tmp_path / "empty.yaml"
    empty_file.write_text("", encoding="utf-8")
    assert load_domain_config("empty.yaml", config_dir=tmp_path) == {}

    list_file = tmp_path / "list.yaml"
    list_file.write_text("- alpha\n- beta\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must be a YAML mapping"):
        load_domain_config("list.yaml", config_dir=tmp_path)

    mapping_file = tmp_path / "mapping.yaml"
    mapping_file.write_text("status: proposed\ncount: 3\n", encoding="utf-8")
    assert load_domain_config("mapping.yaml", config_dir=tmp_path) == {
        "status": "proposed",
        "count": 3,
    }


def test_production_refuses_placeholder_values() -> None:
    """m-T12: production startup refuses the fake placeholder defaults."""
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="placeholder"):
        Settings(app_env="production")


def test_production_accepts_real_values() -> None:
    """m-T12: production startup succeeds once real values replace the fakes."""
    real = Settings(
        app_env="production",
        database_url="sqlite:///./prod.db",
        sec_user_agent="Real Person contact@example.com",
        password_reset_from_email="no-reply@example.com",
        auth_cookie_secure=True,
    )
    assert real.app_env == "production"


def test_production_refuses_insecure_cookies() -> None:
    """M42: production startup refuses auth_cookie_secure=False, even with real secrets."""
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="auth_cookie_secure"):
        Settings(
            app_env="production",
            database_url="sqlite:///./prod.db",
            sec_user_agent="Real Person contact@example.com",
            password_reset_from_email="no-reply@example.com",
            auth_cookie_secure=False,
        )


def test_production_placeholder_check_covers_all_placeholder_settings() -> None:
    """m-P21: every placeholder-valued setting refuses production startup."""
    from pydantic import ValidationError

    real_kwargs = {
        "app_env": "production",
        "database_url": "sqlite:///./prod.db",
        "sec_user_agent": "Real Person contact@example.com",
        "password_reset_from_email": "no-reply@example.com",
        "auth_cookie_secure": True,
    }
    fake_values = {
        "database_url": "postgresql://user:fake_password@localhost:5432/db",
        "sec_user_agent": "fake-agent contact@example.com",
        "password_reset_from_email": "fake@example.com",
    }
    for field, fake_value in fake_values.items():
        kwargs = dict(real_kwargs)
        kwargs[field] = fake_value
        with pytest.raises(ValidationError, match="placeholder"):
            Settings(**kwargs)  # type: ignore[arg-type]


def test_samesite_none_requires_secure_cookie() -> None:
    """m-P22: samesite=none without secure=True is refused in any environment."""
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="samesite"):
        Settings(auth_cookie_samesite="none", auth_cookie_secure=False)
    allowed = Settings(auth_cookie_samesite="none", auth_cookie_secure=True)
    assert allowed.auth_cookie_samesite == "none"


def test_load_domain_config_returns_a_deep_copy(tmp_path: Path) -> None:
    """Code NIT: mutating a returned config must not corrupt the cached copy."""
    mapping_file = tmp_path / "nested.yaml"
    mapping_file.write_text("outer:\n  inner: original\n", encoding="utf-8")
    first = load_domain_config("nested.yaml", config_dir=tmp_path)
    first["outer"]["inner"] = "mutated"
    second = load_domain_config("nested.yaml", config_dir=tmp_path)
    assert second == {"outer": {"inner": "original"}}


def test_provider_keys_are_secret_str_and_masked() -> None:
    """Provider keys are SecretStr: empty by default, masked in repr/dump."""
    from pydantic import SecretStr

    loaded = Settings(gemini_api_key=SecretStr("x"), groq_api_key=SecretStr("y"))
    for field in (
        "twelve_data_api_key",
        "massive_api_key",
        "bls_api_key",
        "bea_api_key",
        "gemini_api_key",
        "groq_api_key",
    ):
        assert isinstance(getattr(loaded, field), SecretStr), field
    assert loaded.gemini_api_key.get_secret_value() == "x"
    assert loaded.twelve_data_api_key.get_secret_value() == ""
    assert "test-gemini-key" not in repr(loaded)
    assert "test-groq-key" not in str(loaded.model_dump())


def test_rate_limit_from_config_reads_yaml_and_falls_back_safely() -> None:
    """Config limits win; a missing section never disables limiting."""
    from app.core.config import rate_limit_from_config

    assert rate_limit_from_config("explain", default_max_requests=99) == (30, 60.0)
    assert rate_limit_from_config("verify", default_max_requests=99) == (60, 60.0)
    assert rate_limit_from_config("assistant_ask", default_max_requests=99) == (30, 60.0)
    assert rate_limit_from_config("assistant_voice", default_max_requests=99) == (10, 60.0)
    assert rate_limit_from_config("no_such_section", default_max_requests=99) == (99, 60.0)
