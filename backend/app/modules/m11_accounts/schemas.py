"""M11 HTTP request and response Pydantic schemas."""

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.auth import LanguagePreference, User


class RegisterRequest(BaseModel):
    """Registration payload (FR-19.1)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)


class LoginRequest(BaseModel):
    """Login payload (FR-19.2)."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)


class PasswordChangeRequest(BaseModel):
    """Authenticated password change payload (FR-19.4)."""

    model_config = ConfigDict(extra="forbid")

    old_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class PasswordResetRequest(BaseModel):
    """Password reset request payload (FR-19.5)."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)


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
