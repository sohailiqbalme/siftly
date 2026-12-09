"""M8 Fundamental Analyst Assistant HTTP request and response Pydantic schemas."""

from pydantic import BaseModel, Field

from app.contracts.assistant import AssistantLanguage


class AskRequest(BaseModel):
    """One assistant question (FR-12, FR-17)."""

    question: str = Field(min_length=1, max_length=1000)
    language: AssistantLanguage | None = None
    peer_company_ids: list[str] | None = None
    speak_answer: bool = False


class VoiceAskRequest(BaseModel):
    """One spoken assistant question: base64 audio in JSON, not raw bytes (FR-16)."""

    audio_base64: str = Field(min_length=1)
    language: AssistantLanguage | None = None
    peer_company_ids: list[str] | None = None
