"""M11 HTTP request and response Pydantic schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.contracts.auth import LanguagePreference, User


class RegisterRequest(BaseModel):
    """Registration payload (FR-19.1)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    email: EmailStr = Field(max_length=320)
    password: str = Field(min_length=1, max_length=256)


class LoginRequest(BaseModel):
    """Login payload (FR-19.2)."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=320)
    password: str = Field(min_length=1, max_length=256)


class PasswordChangeRequest(BaseModel):
    """Authenticated password change payload (FR-19.4)."""

    model_config = ConfigDict(extra="forbid")

    old_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class PasswordResetRequest(BaseModel):
    """Password reset request payload (FR-19.5)."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=320)


class PasswordResetConfirmRequest(BaseModel):
    """Single-use password reset confirmation payload (FR-19.5)."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class VerifyEmailRequest(BaseModel):
    """Single-use email verification payload (FR-19.11)."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=256)


class UpdateProfileRequest(BaseModel):
    """Self-profile update payload (FR-19.6). Forbids role/email/privilege fields."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    bio: str | None = Field(default=None, max_length=1000)
    language_preference: LanguagePreference | None = None


class DeleteAccountRequest(BaseModel):
    """Account deletion confirmation payload (FR-19.7)."""

    model_config = ConfigDict(extra="forbid")

    confirm: bool = False


class AuthMessageResponse(BaseModel):
    """Bilingual status response for auth operations."""

    message: str
    message_ur: str


class AuthUserResponse(BaseModel):
    """Response carrying a single sanitized User contract (no password_hash)."""

    user: User


class UserListResponse(BaseModel):
    """Admin-only list of users (FR-19.8)."""

    users: list[User]


class CreateApiKeyRequest(BaseModel):
    """API-key creation payload (FR-22.4). The name is a user-chosen label only."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)


class ApiKeyMetadataResponse(BaseModel):
    """Non-secret API-key metadata. Never carries the plaintext or its hash."""

    id: str
    name: str
    key_prefix: str
    created_at: datetime
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None


class ApiKeyCreatedResponse(BaseModel):
    """Creation response: the plaintext key appears here exactly once (FR-22.4)."""

    api_key: str
    key: ApiKeyMetadataResponse
    message: str
    message_ur: str


class ApiKeyListResponse(BaseModel):
    """The caller's own API keys, metadata only."""

    keys: list[ApiKeyMetadataResponse]
