"""DRAFT: Auth models. Needs team approval.

User, session/token and audit log event shapes for FR-19 (M11). Do not build on these
models until a human approves them.
"""

from datetime import datetime

from pydantic import BaseModel, Field


class User(BaseModel):
    """A registered user. DRAFT: needs team approval."""

    id: str
    name: str
    email: str
    role: str = Field(description="'User' or 'Admin'. Exactly two roles.")
    bio: str = ""
    language_preference: str = "en"
    email_verified: bool = False
    created_at: datetime


class SessionToken(BaseModel):
    """A login session token. DRAFT: needs team approval."""

    token: str
    user_id: str
    expires_at: datetime


class AuditLogEvent(BaseModel):
    """One login event, written to the audit log. DRAFT: needs team approval."""

    id: str
    user_id: str
    event: str = Field(description="e.g. login, logout, login_failed, password_reset.")
    time: datetime
    result: str = Field(description="e.g. success, failed.")
