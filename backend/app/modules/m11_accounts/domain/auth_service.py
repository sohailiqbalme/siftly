"""M11 core authentication and account workflows (FR-19.1 to FR-19.11)."""

from datetime import timedelta

from sqlalchemy.orm import Session

from app.contracts.auth import LanguagePreference, Role, User
from app.core.config import settings
from app.modules.m11_accounts import repository
from app.modules.m11_accounts.adapters.email_sender import EmailSender
from app.modules.m11_accounts.domain.email_address import normalize_email
from app.modules.m11_accounts.domain.password_hasher import (
    hash_password,
    validate_password_policy,
    verify_password,
)
from app.modules.m11_accounts.domain.rate_limiter import AuthRateLimiter
from app.modules.m11_accounts.domain.token_service import (
    compute_expiry,
    ensure_utc,
    generate_opaque_token,
    hash_token,
    utc_now,
)
from app.modules.m11_accounts.models import UserRow


class AuthDomainError(Exception):
    """Domain error mapped to the standard bilingual ErrorResponse."""

    def __init__(self, code: str, status_code: int) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


# Fixed Argon2id hash of a password that is never a real credential. Verifying
# against it on the unknown-email login path costs the same as a real verify,
# so login timing does not reveal whether an email exists (A1 review fix).
_DUMMY_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$12k9FONdUE38uvdYaRKZJA"
    "$lQGrLW3kwVcUeb1Ofr9qjyc08LR1BDpcmMhBNpATb8I"
)


def user_contract_from_row(row: UserRow) -> User:
    """Map a user row to the sanitized User contract (no password_hash)."""
    role: Role = "Admin" if row.role == "Admin" else "User"
    lang: LanguagePreference = "ur" if row.language_preference == "ur" else "en"
    return User(
        id=row.id,
        name=row.name,
        email=row.email,
        role=role,
        bio=row.bio,
        language_preference=lang,
        email_verified=row.email_verified,
        is_active=row.is_active,
        created_at=ensure_utc(row.created_at),
    )


def register_user(
    db: Session,
    *,
    name: str,
    email: str,
    password: str,
    email_sender: EmailSender,
) -> User:
    """Register a new User account and send a single-use email-verification token (FR-19.1)."""
    normalized_email = normalize_email(email)
    clean_name = name.strip()
    if not clean_name or "@" not in normalized_email:
        raise AuthDomainError("validation_error", 422)
    if not validate_password_policy(password):
        raise AuthDomainError("invalid_password", 422)
    if repository.get_user_by_email(db, normalized_email) is not None:
        # Dummy hash so the existing-email path costs the same Argon2
        # work as a real registration; timing must not reveal that the
        # email is already registered. The result is discarded.
        hash_password(password)
        raise AuthDomainError("email_exists", 409)

    user_row = repository.create_user(
        db,
        name=clean_name,
        email=normalized_email,
        password_hash=hash_password(password),
        role="User",
    )
    raw_verify_token = generate_opaque_token()
    repository.create_one_time_token(
        db,
        user_id=user_row.id,
        token_hash=hash_token(raw_verify_token),
        purpose="email_verify",
        expires_at=compute_expiry(settings.email_verification_expire_minutes),
    )
    repository.record_audit_event(db, user_id=user_row.id, event="register", result="success")
    db.commit()
    email_sender.send_verification_email(user_row.email, raw_verify_token)
    return user_contract_from_row(user_row)


def login_user(
    db: Session,
    *,
    email: str,
    password: str,
    client_ip: str,
    rate_limiter: AuthRateLimiter,
    previous_session_token: str | None = None,
) -> tuple[User, str]:
    """Authenticate credentials, enforce lockout/rate limit, rotate session token (FR-19.2)."""
    normalized_email = normalize_email(email)
    if not rate_limiter.allow_login(client_ip, normalized_email):
        existing = repository.get_user_by_email(db, normalized_email)
        if existing is not None:
            repository.record_audit_event(
                db, user_id=existing.id, event="login_failed", result="rate_limited"
            )
            db.commit()
        raise AuthDomainError("rate_limited", 429)

    user_row = repository.get_user_by_email(db, normalized_email)
    if user_row is None:
        # Dummy verify so unknown-email timing matches a real password check.
        verify_password(password, _DUMMY_PASSWORD_HASH)
        raise AuthDomainError("invalid_credentials", 401)

    now = utc_now()
    if not user_row.is_active:
        # Dummy verify: disabled/locked must cost the same as a real
        # password check, or timing reveals the account state.
        verify_password(password, _DUMMY_PASSWORD_HASH)
        repository.record_audit_event(
            db, user_id=user_row.id, event="login_failed", result="disabled"
        )
        db.commit()
        raise AuthDomainError("invalid_credentials", 401)

    if user_row.locked_until is not None and ensure_utc(user_row.locked_until) > now:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        repository.record_audit_event(
            db, user_id=user_row.id, event="login_failed", result="locked"
        )
        db.commit()
        raise AuthDomainError("invalid_credentials", 401)

    if not verify_password(password, user_row.password_hash):
        user_row.failed_login_count += 1
        max_attempts = rate_limiter.limits.lockout_max_failed_attempts
        if user_row.failed_login_count >= max_attempts:
            user_row.locked_until = now + timedelta(minutes=rate_limiter.limits.lockout_minutes)
            audit_result = "locked"
        else:
            audit_result = "failed"
        repository.record_audit_event(
            db, user_id=user_row.id, event="login_failed", result=audit_result
        )
        db.commit()
        raise AuthDomainError("invalid_credentials", 401)

    if settings.auth_require_verified_email and not user_row.email_verified:
        repository.record_audit_event(
            db, user_id=user_row.id, event="login_failed", result="unverified"
        )
        db.commit()
        raise AuthDomainError("invalid_credentials", 401)

    if previous_session_token:
        repository.revoke_session_by_hash(db, hash_token(previous_session_token))

    user_row.failed_login_count = 0
    user_row.locked_until = None
    raw_session_token = generate_opaque_token()
    repository.create_session(
        db,
        user_id=user_row.id,
        token_hash=hash_token(raw_session_token),
        expires_at=compute_expiry(settings.session_expire_minutes, now=now),
    )
    repository.record_audit_event(db, user_id=user_row.id, event="login", result="success")
    db.commit()
    return user_contract_from_row(user_row), raw_session_token


def authenticate_session(db: Session, raw_session_token: str | None) -> User | None:
    """Resolve an active User from an opaque session token, or None if invalid/expired."""
    if not raw_session_token:
        return None
    session_row = repository.get_active_session_by_hash(db, hash_token(raw_session_token))
    if session_row is None:
        return None
    user_row = repository.get_user_by_id(db, session_row.user_id)
    if user_row is None or not user_row.is_active:
        return None
    return user_contract_from_row(user_row)


def logout_user(db: Session, *, user: User, raw_session_token: str) -> None:
    """Invalidate the current session server-side and record audit event (FR-19.3)."""
    repository.revoke_session_by_hash(db, hash_token(raw_session_token))
    repository.record_audit_event(db, user_id=user.id, event="logout", result="success")
    db.commit()


def change_password(
    db: Session,
    *,
    user_id: str,
    old_password: str,
    new_password: str,
    current_session_token: str,
) -> None:
    """Verify old password, set new Argon2id hash, and revoke other sessions (FR-19.4)."""
    user_row = repository.get_user_by_id(db, user_id)
    if user_row is None or not user_row.is_active:
        raise AuthDomainError("unauthorized", 401)
    if not verify_password(old_password, user_row.password_hash):
        repository.record_audit_event(
            db, user_id=user_row.id, event="password_change", result="failed"
        )
        db.commit()
        raise AuthDomainError("invalid_password", 400)
    if not validate_password_policy(new_password):
        raise AuthDomainError("invalid_password", 422)

    user_row.password_hash = hash_password(new_password)
    repository.revoke_all_user_sessions(
        db, user_row.id, exclude_token_hash=hash_token(current_session_token)
    )
    repository.record_audit_event(
        db, user_id=user_row.id, event="password_change", result="success"
    )
    db.commit()


def request_password_reset(
    db: Session,
    *,
    email: str,
    rate_limiter: AuthRateLimiter,
    email_sender: EmailSender,
    client_ip: str = "unknown",
) -> None:
    """Send password-reset link if active account exists; never leak existence (FR-19.5)."""
    normalized_email = normalize_email(email)
    if not rate_limiter.allow_reset_request(normalized_email, client_ip):
        raise AuthDomainError("rate_limited", 429)

    user_row = repository.get_user_by_email(db, normalized_email)
    if user_row is None or not user_row.is_active:
        return

    raw_reset_token = generate_opaque_token()
    repository.create_one_time_token(
        db,
        user_id=user_row.id,
        token_hash=hash_token(raw_reset_token),
        purpose="password_reset",
        expires_at=compute_expiry(settings.password_reset_expire_minutes),
    )
    repository.record_audit_event(
        db, user_id=user_row.id, event="password_reset_request", result="success"
    )
    db.commit()
    email_sender.send_password_reset_email(user_row.email, raw_reset_token)


def confirm_password_reset(
    db: Session,
    *,
    token: str,
    new_password: str,
) -> None:
    """Validate single-use reset token, update password, revoke sessions (FR-19.5)."""
    if not validate_password_policy(new_password):
        raise AuthDomainError("invalid_password", 422)

    token_row = repository.consume_one_time_token(
        db,
        token_hash=hash_token(token),
        purpose="password_reset",
    )
    if token_row is None:
        raise AuthDomainError("invalid_token", 400)

    user_row = repository.get_user_by_id(db, token_row.user_id)
    if user_row is None or not user_row.is_active:
        raise AuthDomainError("invalid_token", 400)

    user_row.password_hash = hash_password(new_password)
    user_row.failed_login_count = 0
    user_row.locked_until = None
    repository.revoke_all_user_sessions(db, user_row.id)
    repository.record_audit_event(db, user_id=user_row.id, event="password_reset", result="success")
    db.commit()


def verify_email(db: Session, *, token: str) -> User:
    """Confirm single-use verification token and flip email_verified=True (FR-19.11)."""
    token_row = repository.consume_one_time_token(
        db,
        token_hash=hash_token(token),
        purpose="email_verify",
    )
    if token_row is None:
        raise AuthDomainError("invalid_token", 400)

    user_row = repository.get_user_by_id(db, token_row.user_id)
    if user_row is None or not user_row.is_active:
        raise AuthDomainError("invalid_token", 400)

    user_row.email_verified = True
    repository.record_audit_event(db, user_id=user_row.id, event="email_verify", result="success")
    db.commit()
    return user_contract_from_row(user_row)


def update_own_profile(
    db: Session,
    *,
    user_id: str,
    name: str | None = None,
    bio: str | None = None,
    language_preference: LanguagePreference | None = None,
) -> User:
    """Update only the authenticated user's own name, bio, and language preference (FR-19.6)."""
    user_row = repository.get_user_by_id(db, user_id)
    if user_row is None or not user_row.is_active:
        raise AuthDomainError("unauthorized", 401)
    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise AuthDomainError("validation_error", 422)
        user_row.name = clean_name
    if bio is not None:
        user_row.bio = bio
    if language_preference is not None:
        user_row.language_preference = language_preference
    db.commit()
    return user_contract_from_row(user_row)


def delete_own_account(db: Session, *, user_id: str, confirm: bool) -> None:
    """Delete user account after explicit confirmation while retaining audit log (FR-19.7)."""
    if not confirm:
        raise AuthDomainError("confirmation_required", 400)
    user_row = repository.get_user_by_id(db, user_id)
    if user_row is None:
        raise AuthDomainError("unauthorized", 401)

    repository.record_audit_event(db, user_id=user_id, event="account_delete", result="success")
    repository.delete_user_and_tokens(db, user_id)
    db.commit()


def list_all_users(db: Session, *, limit: int = 50, offset: int = 0) -> list[User]:
    """Return registered users (Admin only, FR-19.8), paginated (m-P3-27)."""
    return [
        user_contract_from_row(row) for row in repository.list_users(db, limit=limit, offset=offset)
    ]


def disable_user_account(db: Session, *, target_user_id: str, actor_user_id: str) -> User:
    """Disable a user account and revoke all sessions and API keys (Admin only, FR-19.8).

    Refuses self-disable and disabling the last active admin. The actor is
    recorded in the audit log as a second event row under the actor's own
    user_id; the audit table has no actor column (schema change is a
    developer decision), so no actor column is added here.
    """
    user_row = repository.get_user_by_id(db, target_user_id)
    if user_row is None:
        raise AuthDomainError("not_found", 404)
    if target_user_id == actor_user_id:
        raise AuthDomainError("forbidden", 403)
    if user_row.role == "Admin" and repository.count_active_admins(db) <= 1:
        raise AuthDomainError("forbidden", 403)
    user_row.is_active = False
    repository.revoke_all_user_sessions(db, user_row.id)
    repository.revoke_all_user_api_keys(db, user_row.id)
    repository.record_audit_event(
        db, user_id=user_row.id, event="account_disable", result="success"
    )
    repository.record_audit_event(
        db, user_id=actor_user_id, event="admin_account_disable", result="success"
    )
    db.commit()
    return user_contract_from_row(user_row)
