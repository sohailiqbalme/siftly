"""Unit tests for M11 DevEmailSender log redaction."""

import logging

import pytest

from app.core.config import settings
from app.modules.m11_accounts.adapters.email_sender import DevEmailSender, logger

pytestmark = pytest.mark.unit


@pytest.fixture
def _enabled_email_logger(monkeypatch: pytest.MonkeyPatch) -> None:
    """Re-enable the email_sender logger for this test.

    Alembic's fileConfig (alembic.ini) disables pre-existing loggers when a
    migration runs in-process, so a test that runs after an alembic upgrade
    would otherwise see no log records at all.
    """
    monkeypatch.setattr(logger, "disabled", False)


def test_dev_email_sender_never_logs_raw_tokens(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    _enabled_email_logger: None,
) -> None:
    """T7: with auth_dev_log_links on, both dev notices log but the raw token never appears."""
    monkeypatch.setattr(settings, "auth_dev_log_links", True)
    sender = DevEmailSender()
    raw_token = "SECRET-RAW-TOKEN-abcdef123456"

    with caplog.at_level(
        logging.INFO,
        logger="app.modules.m11_accounts.adapters.email_sender",
    ):
        sender.send_verification_email("user@example.com", raw_token)
        sender.send_password_reset_email("user@example.com", raw_token)

    assert raw_token not in caplog.text
    assert "user@example.com" in caplog.text
    assert "token redacted from logs" in caplog.text


def test_dev_email_sender_stays_silent_without_log_links_opt_in(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    _enabled_email_logger: None,
) -> None:
    """T7: with auth_dev_log_links off, no dev notice is logged at all."""
    monkeypatch.setattr(settings, "auth_dev_log_links", False)
    sender = DevEmailSender()

    with caplog.at_level(
        logging.INFO,
        logger="app.modules.m11_accounts.adapters.email_sender",
    ):
        sender.send_verification_email("user@example.com", "SECRET-RAW-TOKEN-abcdef123456")

    assert caplog.text == ""
