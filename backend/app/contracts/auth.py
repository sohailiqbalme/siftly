"""DRAFT: Auth models (FR-19, M11). Needs team approval.

User, session/token and audit log event shapes for FR-19 (M11). Do not build on these
models until a human approves them.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["User", "Admin"]


class User(BaseModel):
    """A registered user. DRAFT: needs team approval."""

    id: str
    name: str
    email: str
    role: Role = Field(description="'User' or 'Admin'. Exactly two roles.")
    bio: str = ""
    language_preference: Literal["en", "ur"] = "en"
    email_verified: bool = False
    created_at: datetime


class SessionToken(BaseModel):
    """A login session token. DRAFT: needs team approval."""

    token: str
    user_id: str
    expires_at: datetime


class AuditLogEvent(BaseModel):
    """One sensitive security/auth event written to the audit log (FR-23.6). DRAFT."""

    id: str
    user_id: str
    event: str = Field(
        description="e.g. login, logout, login_failed, password_reset, api_key_create."
    )
    time: datetime
    result: str = Field(description="e.g. success, failed.")
