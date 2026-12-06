"""M11 outbound auth email adapter (verification and password-reset links).

No external mail provider is invented here. When no configured mail provider exists,
DevEmailSender skips external delivery and logs only a redacted dev notice if
AUTH_DEV_LOG_LINKS=true (never enabled in production; raw tokens are never logged).
"""

import logging
from typing import Protocol

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailSender(Protocol):
    """Port for sending account verification and password-reset links."""

    def send_verification_email(self, to_email: str, token: str) -> None:
        """Deliver an email-verification link containing `token` to `to_email`."""

    def send_password_reset_email(self, to_email: str, token: str) -> None:
        """Deliver a password-reset link containing `token` to `to_email`."""


class DevEmailSender:
    """Safe default email adapter when no mail provider is configured."""

    def send_verification_email(self, to_email: str, token: str) -> None:
        """Record redacted dev notice only when explicitly enabled; never log raw tokens."""
        del token  # Never log raw verification tokens.
        if settings.auth_dev_log_links:
            logger.info(
                "Dev mode: verification email queued for %s (token redacted from logs)",
                to_email,
            )

    def send_password_reset_email(self, to_email: str, token: str) -> None:
        """Record redacted dev notice only when explicitly enabled; never log raw tokens."""
        del token  # Never log raw reset tokens.
        if settings.auth_dev_log_links:
            logger.info(
                "Dev mode: password-reset email queued for %s (token redacted from logs)",
                to_email,
            )
