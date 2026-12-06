"""M11 auth rate-limiting and lockout policy loaded from config/rate_limits.yaml."""

from dataclasses import dataclass

from app.core.config import load_domain_config
from app.core.security import SlidingWindowRateLimiter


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
    """Enforces provisional per-IP+email login and per-email reset rate limits."""

    def __init__(self, limits: AuthLimitsConfig | None = None) -> None:
        self.limits = limits if limits is not None else load_auth_limits()
        self._login_limiter = SlidingWindowRateLimiter(
            max_requests=self.limits.login_max_requests,
            window_seconds=self.limits.login_window_seconds,
        )
        self._reset_limiter = SlidingWindowRateLimiter(
            max_requests=self.limits.reset_max_requests,
            window_seconds=self.limits.reset_window_seconds,
        )

    def allow_login(self, client_ip: str, email: str) -> bool:
        """Return True if login attempt is within rate limit for IP + normalized email."""
        key = f"login:{client_ip}:{email.strip().lower()}"
        return self._login_limiter.allow(key)

    def allow_reset_request(self, email: str) -> bool:
        """Return True if password-reset request is within rate limit for normalized email."""
        key = f"reset:{email.strip().lower()}"
        return self._reset_limiter.allow(key)
