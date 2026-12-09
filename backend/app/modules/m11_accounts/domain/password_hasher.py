"""M11 password hashing with Argon2id (D0 / ADR-0015) and provisional password policy."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import load_domain_config

_HASHER = PasswordHasher()

# Minimum password length, loaded once per process (P7 review fix: the YAML
# file was re-parsed on every password check).
_MIN_PASSWORD_LENGTH: int | None = None


def get_min_password_length() -> int:
    """Return provisional minimum password length from config (TODO(supervisor))."""
    global _MIN_PASSWORD_LENGTH
    if _MIN_PASSWORD_LENGTH is None:
        cfg = load_domain_config("rate_limits.yaml")
        policy = cfg.get("password_policy", {})
        raw = policy.get("min_length", 8)
        _MIN_PASSWORD_LENGTH = int(raw) if isinstance(raw, int) and raw > 0 else 8
    return _MIN_PASSWORD_LENGTH


def validate_password_policy(password: str) -> bool:
    """Validate plaintext password against provisional policy (min 8 chars, TODO(supervisor))."""
    return len(password) >= get_min_password_length()


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id. Never store or log plaintext."""
    return _HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its Argon2id hash in constant time."""
    try:
        return bool(_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
