"""M8 Fundamental Analyst Assistant FastAPI router (/api/v1/assistant).

Auth posture: every endpoint requires login (`require_current_user`).
Ask is per-user rate limited; voice-ask and transcribe share a tighter
per-user transcription limit. Audio bodies are length-capped by schema
before base64 decoding, and unknown audio containers are rejected in
the API layer before any provider call.
"""

import base64
import binascii
import json
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.contracts.assistant import AssistantAnswer, AssistantHistoryEntry
from app.contracts.auth import User
from app.core.db import get_db
from app.core.errors import ErrorResponse
from app.modules.m8_assistant import api
from app.modules.m8_assistant.domain.errors import AssistantDomainError
from app.modules.m8_assistant.domain.rate_limit import (
    check_ask_rate_limit,
    check_voice_rate_limit,
)
from app.modules.m8_assistant.schemas import (
    MAX_AUDIO_BASE64_LENGTH,
    AskRequest,
    HistoryDeleteRequest,
    HistoryDeleteResponse,
    HistoryExportEntry,
    HistoryRetentionResponse,
    StandaloneAskRequest,
    TranscribeRequest,
    TranscribeResponse,
    VoiceAskRequest,
)
from app.modules.m11_accounts.api import require_current_user

router = APIRouter(prefix="/assistant", tags=["assistant"])

_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}

# Voice also fails closed with 503 provider_unavailable when speech
# transcription is unconfigured or the provider fails (FR-16, FR-24).
_VOICE_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_ERROR_RESPONSES,
    503: {"model": ErrorResponse},
}


def _decode_audio(audio_base64: str) -> bytes:
    """Decode base64 audio, length-capped before decoding (FR-16)."""
    if len(audio_base64) > MAX_AUDIO_BASE64_LENGTH:
        raise AssistantDomainError("validation_error", 422)
    try:
        return base64.b64decode(audio_base64, validate=True)
    except (binascii.Error, ValueError):
        raise AssistantDomainError("validation_error", 422) from None


@router.post(
    "/ask",
    response_model=AssistantAnswer,
    responses=_ERROR_RESPONSES,
)
def ask_standalone_question(
    body: StandaloneAskRequest,
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> AssistantAnswer:
    """Ask one question, company optional in the body (FR-12, FR-19).

    Without `company_id` the standalone assistant answers educational,
    methodology, and product-help questions deterministically from the
    published catalogue; a company-specific question honestly asks for
    a company first. With `company_id` it is the company ask below.
    Login is required either way: every answer is saved to history.
    """
    check_ask_rate_limit(user.id)
    return api.ask_standalone_question(
        db,
        user,
        body.question,
        language=body.language,
        company_id=body.company_id,
        peer_company_ids=body.peer_company_ids,
        speak_answer=body.speak_answer,
        conversation_id=body.conversation_id,
    )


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
    check_ask_rate_limit(user.id)
    return api.ask_question(
        db,
        user,
        company_id,
        body.question,
        language=body.language,
        peer_company_ids=body.peer_company_ids,
        speak_answer=body.speak_answer,
        conversation_id=body.conversation_id,
    )


@router.post(
    "/transcribe",
    response_model=TranscribeResponse,
    responses=_VOICE_ERROR_RESPONSES,
)
def transcribe_voice_clip(
    body: TranscribeRequest,
    user: User = Depends(require_current_user),
) -> TranscribeResponse:
    """Transcribe one voice clip only; edit it, then ask via /ask (FR-16)."""
    check_voice_rate_limit(user.id)
    transcription = api.transcribe_audio(
        user, _decode_audio(body.audio_base64), language=body.language
    )
    return TranscribeResponse(transcript=transcription.transcript, language=transcription.language)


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
    check_voice_rate_limit(user.id)
    return api.ask_question_by_voice(
        db,
        user,
        company_id,
        _decode_audio(body.audio_base64),
        language=body.language,
        peer_company_ids=body.peer_company_ids,
        conversation_id=body.conversation_id,
    )


@router.get(
    "/history/export",
    response_model=list[HistoryExportEntry],
    responses={401: {"model": ErrorResponse}},
)
def export_own_history(
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    """Export the caller's own history, minimised (P10-007)."""
    return api.export_own_history(db, user)


@router.post(
    "/history/delete",
    response_model=HistoryDeleteResponse,
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def delete_own_history_entries(
    body: HistoryDeleteRequest,
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> HistoryDeleteResponse:
    """Delete named entries from the caller's own history only (P09-027)."""
    return HistoryDeleteResponse(deleted=api.delete_history_entries(db, user, body.entry_ids))


@router.post(
    "/history/retention/run",
    response_model=HistoryRetentionResponse,
    responses={401: {"model": ErrorResponse}},
)
def run_own_history_retention(
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> HistoryRetentionResponse:
    """Delete the caller's expired history under the retention policy."""
    return HistoryRetentionResponse.model_validate(api.run_history_retention(db, user))


@router.delete(
    "/history/{entry_id}",
    response_model=HistoryDeleteResponse,
    responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
def delete_own_history_entry(
    entry_id: str,
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> HistoryDeleteResponse:
    """Delete one entry from the caller's own history (P09-027)."""
    api.delete_history_entry(db, user, entry_id)
    return HistoryDeleteResponse(deleted=1)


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
    "/history/export.json",
    responses={
        401: {"model": ErrorResponse},
        200: {"content": {"application/json": {"schema": {"type": "object"}}}},
    },
)
def export_own_history_json(
    user: User = Depends(require_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Download the caller's own history export (login, owner only).

    Minimised by the history policy: question, verified answer,
    language, company, time and cited source names — never another
    user's entries, ids, secrets or raw provider payloads (P10-006/007).
    """
    entries = api.export_own_history(db, user)
    return Response(
        content=json.dumps({"entries": entries, "count": len(entries)}, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="assistant-history.json"'},
    )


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
