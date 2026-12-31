"""M8 Fundamental Analyst Assistant HTTP request and response Pydantic schemas."""

from pydantic import BaseModel, ConfigDict, Field

from app.contracts.assistant import AssistantLanguage

# Base64 length cap for a 5 MB clip (D75): 4 * ceil(5 * 1024 * 1024 / 3).
# Enforced by schema validation BEFORE any base64 decoding happens, so
# an oversized body is rejected without allocating the decoded bytes.
# If the configured byte cap (voice.max_audio_bytes) is ever raised,
# raise this cap with it.
MAX_AUDIO_BASE64_LENGTH = 6_990_508


class AskRequest(BaseModel):
    """One assistant question (FR-12, FR-17)."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1000)
    language: AssistantLanguage | None = None
    peer_company_ids: list[str] | None = Field(default=None, max_length=50)
    speak_answer: bool = False


class StandaloneAskRequest(BaseModel):
    """One assistant question with an optional company (FR-12).

    `company_id` omitted or null asks the standalone educational
    assistant; a company id routes to the same company ask as
    `POST /assistant/companies/{company_id}/ask`.
    """

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=1000)
    language: AssistantLanguage | None = None
    company_id: str | None = Field(default=None, min_length=1, max_length=128)
    peer_company_ids: list[str] | None = Field(default=None, max_length=50)
    speak_answer: bool = False


class VoiceAskRequest(BaseModel):
    """One spoken assistant question: base64 audio in JSON, not raw bytes (FR-16)."""

    model_config = ConfigDict(extra="forbid")

    audio_base64: str = Field(min_length=1, max_length=MAX_AUDIO_BASE64_LENGTH)
    language: AssistantLanguage | None = None
    peer_company_ids: list[str] | None = Field(default=None, max_length=50)


class TranscribeRequest(BaseModel):
    """One voice clip to transcribe only, for the edit-before-ask flow (FR-16)."""

    model_config = ConfigDict(extra="forbid")

    audio_base64: str = Field(min_length=1, max_length=MAX_AUDIO_BASE64_LENGTH)
    language: AssistantLanguage | None = None


class TranscribeResponse(BaseModel):
    """The editable transcript of one voice clip (FR-16)."""

    transcript: str = Field(min_length=1)
    language: AssistantLanguage
