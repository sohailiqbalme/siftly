"""M8 Fundamental Analyst Assistant FastAPI router (/api/v1/assistant)."""

import base64
import binascii
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.contracts.assistant import AssistantAnswer, AssistantHistoryEntry
from app.contracts.auth import User
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.modules.m8_assistant import api
from app.modules.m8_assistant.domain.errors import AssistantDomainError
from app.modules.m8_assistant.schemas import AskRequest, VoiceAskRequest
from app.modules.m11_accounts.api import require_current_user

router = APIRouter(prefix="/assistant", tags=["assistant"])

_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}

# Voice also fails closed with 503 provider_unavailable when speech
# transcription is unconfigured or the provider fails (FR-16, FR-24).
_VOICE_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_ERROR_RESPONSES,
    503: {"model": ErrorResponse},
}


@router.post(
    "/companies/{company_id}/ask",
    response_model=AssistantAnswer,
    responses=_ERROR_RESPONSES,
)
def ask_company_question(
    company_id: str,
    body: AskRequest,
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> AssistantAnswer:
    """Ask one question about a company's analysis or a comparison (FR-12)."""
    return api.ask_question(
        db,
        user,
        company_id,
        body.question,
        language=body.language,
        peer_company_ids=body.peer_company_ids,
        speak_answer=body.speak_answer,
    )


@router.post(
    "/companies/{company_id}/voice",
    response_model=AssistantAnswer,
    responses=_VOICE_ERROR_RESPONSES,
)
def ask_company_question_by_voice(
    company_id: str,
    body: VoiceAskRequest,
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> AssistantAnswer:
    """Ask one spoken question; the answer is the same verified text (FR-16)."""
    try:
        audio = base64.b64decode(body.audio_base64, validate=True)
    except (binascii.Error, ValueError):
        raise AssistantDomainError("validation_error", 422) from None
    return api.ask_question_by_voice(
        db,
        user,
        company_id,
        audio,
        language=body.language,
        peer_company_ids=body.peer_company_ids,
    )


@router.get(
    "/history",
    response_model=list[AssistantHistoryEntry],
    responses={401: {"model": ErrorResponse}},
)
def list_own_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> list[AssistantHistoryEntry]:
    """List the logged-in user's own assistant history, newest first (FR-19.9)."""
    return api.list_history(db, user, limit=limit, offset=offset)


@router.get(
    "/history/{entry_id}",
    response_model=AssistantHistoryEntry,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def fetch_history_entry(
    entry_id: str,
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> AssistantHistoryEntry:
    """Return one history entry, only when it belongs to the caller (FR-19.9)."""
    return api.get_history_entry(db, user, entry_id)
