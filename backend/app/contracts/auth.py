"""Auth contracts (FR-19, M11): User, SessionToken, and AuditLogEvent."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["User", "Admin"]
LanguagePreference = Literal["en", "ur"]


class User(BaseModel):
    """A registered user (FR-19.1, FR-19.6, FR-19.8)."""

    id: str
    name: str
    email: str
    role: Role = Field(description="'User' or 'Admin'. Exactly two roles.")
    bio: str = ""
    language_preference: LanguagePreference = "en"
    email_verified: bool = False
    is_active: bool = True
    created_at: datetime


class SessionToken(BaseModel):
    """Server-side session metadata (raw token never stored in DB or exposed in URLs)."""

    session_id: str
    user_id: str
    expires_at: datetime


class AuditLogEvent(BaseModel):
    """One security/auth event written to login_audit (FR-19.10, FR-23.6)."""

    id: str
    user_id: str
    event: str = Field(
        description="e.g. register, login, logout, login_failed, password_change, password_reset."
    )
    time: datetime
    result: str = Field(description="e.g. success, failed, locked, rate_limited.")
