"""M11 auth rate-limiting and lockout policy loaded from config/rate_limits.yaml."""

from dataclasses import dataclass

from app.core.config import load_domain_config
from app.core.security import SlidingWindowRateLimiter
from app.modules.m11_accounts.domain.email_address import normalize_email
from app.modules.m11_accounts.domain.token_service import hash_token


@dataclass(frozen=True)
class AuthLimitsConfig:
    """Provisional auth rate-limit and lockout thresholds (TODO(supervisor))."""

    login_max_requests: int
    login_window_seconds: float
    lockout_max_failed_attempts: int
    lockout_minutes: int
    reset_max_requests: int
    reset_window_seconds: float


def load_auth_limits() -> AuthLimitsConfig:
    """Load provisional auth rate limits from config/rate_limits.yaml (TODO(supervisor))."""
    cfg = load_domain_config("rate_limits.yaml")
    login_cfg = cfg.get("auth_login", {})
    reset_cfg = cfg.get("password_reset_request", {})
    return AuthLimitsConfig(
        login_max_requests=int(login_cfg.get("max_requests") or 10),
        login_window_seconds=float(login_cfg.get("window_minutes") or 15) * 60.0,
        lockout_max_failed_attempts=int(login_cfg.get("max_failed_attempts") or 5),
        lockout_minutes=int(login_cfg.get("lockout_minutes") or 15),
        reset_max_requests=int(reset_cfg.get("max_requests") or 5),
        reset_window_seconds=float(reset_cfg.get("window_minutes") or 60) * 60.0,
    )


class AuthRateLimiter:
    """Enforces per-IP+email login/register and per-email+IP reset/token rate limits."""

    def __init__(self, limits: AuthLimitsConfig | None = None) -> None:
        self.limits = limits if limits is not None else load_auth_limits()
        self._login_limiter = SlidingWindowRateLimiter(
            max_requests=self.limits.login_max_requests,
            window_seconds=self.limits.login_window_seconds,
        )
        self._register_limiter = SlidingWindowRateLimiter(
            max_requests=self.limits.login_max_requests,
            window_seconds=self.limits.login_window_seconds,
        )
        self._reset_limiter = SlidingWindowRateLimiter(
            max_requests=self.limits.reset_max_requests,
            window_seconds=self.limits.reset_window_seconds,
        )
        self._reset_ip_limiter = SlidingWindowRateLimiter(
            max_requests=self.limits.reset_max_requests,
            window_seconds=self.limits.reset_window_seconds,
        )
        self._token_limiter = SlidingWindowRateLimiter(
            max_requests=self.limits.reset_max_requests,
            window_seconds=self.limits.reset_window_seconds,
        )

    def allow_login(self, client_ip: str, email: str) -> bool:
        """Return True if login attempt is within rate limit for IP + normalized email."""
        key = f"login:{client_ip}:{normalize_email(email)}"
        return self._login_limiter.allow(key)

    def allow_register(self, client_ip: str, email: str) -> bool:
        """Return True if registration is within rate limit for IP + normalized email."""
        key = f"register:{client_ip}:{normalize_email(email)}"
        return self._register_limiter.allow(key)

    def allow_reset_request(self, email: str, client_ip: str = "unknown") -> bool:
        """Return True if reset request is within limit for normalized email AND client IP."""
        email_key = f"reset:{normalize_email(email)}"
        ip_key = f"reset-ip:{client_ip}"
        return self._reset_ip_limiter.allow(ip_key) and self._reset_limiter.allow(email_key)

    def allow_token_attempt(self, client_ip: str, token: str) -> bool:
        """Return True if a token-confirm attempt is within limit for IP + token hash.

        The raw token is never used as a key; only its SHA-256 hash is stored.
        """
        key = f"token-confirm:{client_ip}:{hash_token(token)}"
        return self._token_limiter.allow(key)
