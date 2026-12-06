"""Unit tests for core.config settings and extra env-var handling."""

from pathlib import Path

import pytest

from app.core.config import Settings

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
