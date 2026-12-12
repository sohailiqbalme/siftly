"""M8 assistant public Python facade. Other modules import only this file."""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.contracts.assistant import (
    AssistantAnswer,
    AssistantHistoryEntry,
    AssistantLanguage,
    InputMethod,
    VerifiedExplanation,
)
from app.contracts.auth import User
from app.contracts.canonical import FinancialStatement
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison
from app.modules.m2_validation.api import ValidationDomainError, list_valid_statements
from app.modules.m3_analysis.api import AnalysisDomainError, list_latest_metrics
from app.modules.m4_risk.api import RiskDomainError, list_latest_findings
from app.modules.m5_peers.api import (
    PeerDomainError,
    compare_peers,
    list_latest_comparison,
    suggest_peers,
)
from app.modules.m6_evidence.api import ReportDomainError, build_report
from app.modules.m7_explain_verify.api import (
    ExplainDomainError,
    check_question_scope,
    validate_company_has_data,
    verify_statements,
)
from app.modules.m8_assistant import repository
from app.modules.m8_assistant.adapters.speech_adapter import (
    SpeechAdapter,
    SpeechProviderError,
)
from app.modules.m8_assistant.adapters.speech_factory import (
    build_default_speech_adapter,
    voice_caps,
)
from app.modules.m8_assistant.domain import draft_builder, templates
from app.modules.m8_assistant.domain.audio_container import (
    detect_audio_extension,
)
from app.modules.m8_assistant.domain.classifier import (
    QuestionClassification,
    classify_question,
)
from app.modules.m8_assistant.domain.draft_builder import CitedDraft
from app.modules.m8_assistant.domain.errors import AssistantDomainError
from app.modules.m8_assistant.domain.history import new_history_entry

logger = logging.getLogger(__name__)

_DEFAULT_HISTORY_LIMIT = 20
_MAX_HISTORY_LIMIT = 100
# Peers compared when the request names none: the first suggested peers.
# TODO(supervisor): confirm 3 (matches M5 MIN_PEERS, D22; D39).
_SUGGESTED_PEER_COUNT = 3


@dataclass(frozen=True)
class Transcription:
    """One transcribed voice clip: editable text plus its language."""

    transcript: str
    language: AssistantLanguage


def _speech_adapter_or_unavailable(
    speech_adapter: SpeechAdapter | None,
) -> SpeechAdapter:
    """The injected adapter, else the configured one, else fail closed.

    Provider selection and config parsing live in
    `adapters/speech_factory.py`; unconfigured or malformed voice
    config raises the standard bilingual ``provider_unavailable``
    error — voice is honestly unavailable and typing remains the
    fallback; a fake transcript is never returned.
    """
    if speech_adapter is not None:
        return speech_adapter
    try:
        return build_default_speech_adapter()
    except SpeechProviderError as exc:
        logger.warning("Voice transcription unavailable: %s", exc)
        raise AssistantDomainError("provider_unavailable", 503) from exc


def _validate_audio(audio: bytes) -> None:
    """Reject empty, oversized, or unknown-container audio before any call.

    The byte cap comes from config when present (default 5 MB, D75);
    unknown containers are rejected by magic-byte check instead of
    being forwarded to the provider under a guessed filename.
    """
    max_audio_bytes, _max_duration = voice_caps()
    if not audio or len(audio) > max_audio_bytes:
        raise AssistantDomainError("validation_error", 422)
    if detect_audio_extension(audio) is None:
        raise AssistantDomainError("validation_error", 422)


def transcribe_audio(
    user: User,
    audio: bytes,
    *,
    language: str | None = None,
    speech_adapter: SpeechAdapter | None = None,
) -> Transcription:
    """Transcribe one voice clip without asking anything (FR-16).

    Supports the transcribe -> edit -> ask flow: the frontend shows
    the transcript for correction, then sends it through the normal
    typed ask path. Nothing is asked or saved here. Unconfigured
    voice or a provider failure raises ``provider_unavailable`` (503);
    invalid audio raises ``validation_error`` (422).
    """
    _validate_audio(audio)
    adapter = _speech_adapter_or_unavailable(speech_adapter)
    resolved_language = _resolve_language(language, user)
    try:
        transcript = adapter.transcribe(audio, resolved_language)
    except SpeechProviderError as exc:
        logger.warning("Voice transcription failed: %s", exc)
        raise AssistantDomainError("provider_unavailable", 503) from exc
    if not transcript.strip():
        raise AssistantDomainError("provider_unavailable", 503)
    return Transcription(transcript=transcript.strip(), language=resolved_language)


def _resolve_language(requested_language: str | None, user: User) -> AssistantLanguage:
    """Resolve the answer language: request, then the user's preference, then English."""
    language = requested_language or user.language_preference or "en"
    if language == "en":
        return "en"
    if language == "ur":
        return "ur"
    raise AssistantDomainError("validation_error", 422)


def _not_available(
    language: AssistantLanguage, reason: str = "", evidence: list[Evidence] | None = None
) -> VerifiedExplanation:
    """A not-available answer in the requested language, never a guess."""
    cited: list[Evidence] = list(evidence) if evidence is not None else []
    return VerifiedExplanation(
        answer_text=templates.not_available_text(language, reason),
        mode="deterministic_fallback",
        language=language,
        claims=[],
        cited_evidence=cited,
        generated_at=datetime.now(UTC),
    )


def _localize(explanation: VerifiedExplanation, language: AssistantLanguage) -> VerifiedExplanation:
    """Set the answer language, rendering the Urdu decline when declined.

    The M7 deterministic fallback text stays in English when it appears
    (D36 stays open for those templates); only the scope decline has a
    drafted Urdu wording in this step (D43).
    """
    if language == "ur" and explanation.mode == "scope_declined":
        return explanation.model_copy(
            update={"language": "ur", "answer_text": templates.decline_text("ur")}
        )
    return explanation.model_copy(update={"language": language})


def _scope_check(db: Session, company_id: str, question: str) -> VerifiedExplanation | None:
    """Run M7's keyword scope guard directly; return the decline when out of scope.

    The guard runs before any load, so an out-of-scope question needs no
    database and no report build. An in-scope question also validates
    the company here: an unknown company raises 404 and a company with
    no validated statements raises 422 `insufficient_data`.
    """
    declined = check_question_scope(question)
    if declined is not None:
        return declined
    try:
        validate_company_has_data(db, company_id)
    except ExplainDomainError as exc:
        raise AssistantDomainError(exc.code, exc.status_code) from exc
    return None


def _verify(draft: CitedDraft, language: AssistantLanguage) -> VerifiedExplanation:
    """Verify a draft through M7 and set the answer language."""
    verified = verify_statements(draft.statements, draft.evidence, draft.findings)
    return _localize(verified, language)


def _load_latest_metrics_or_none(db: Session, company_id: str) -> list[MetricResult] | None:
    """Return the latest persisted metric results, or None when no run is saved."""
    try:
        return list_latest_metrics(db, company_id)
    except AnalysisDomainError as exc:
        if exc.code == "not_found":
            return None
        raise AssistantDomainError(exc.code, exc.status_code) from exc


def _items_match(items: dict[str, Decimal], inputs: dict[str, str]) -> bool:
    """Return True when the Evidence `current.*` inputs are exactly `items`.

    Evidence inputs stringify the source statement's items, so an exact
    key-and-value match identifies the statement a result was computed
    from.
    """
    if set(items) != set(inputs):
        return False
    return all(str(value) == inputs[key] for key, value in items.items())


def _result_period_types(
    db: Session, company_id: str, results: list[MetricResult]
) -> dict[int, str | None]:
    """Recover each result's statement period_type, or None when unknown.

    MetricResult carries no period_type, so the source statement is found
    by matching the result's Evidence `current.*` inputs against the
    validated statements for the same period_end. A result whose inputs
    match exactly one statement's items gets that statement's type; a
    result with no or several matches stays untyped and keeps the
    previous selection. A statement load failure leaves every result
    untyped rather than failing the ask.
    """
    try:
        statements = list_valid_statements(db, company_id)
    except ValidationDomainError:
        return {}
    by_end: dict[date, list[FinancialStatement]] = {}
    for statement in statements:
        by_end.setdefault(statement.period_end, []).append(statement)
    period_types: dict[int, str | None] = {}
    for result in results:
        candidates = by_end.get(result.period_end, [])
        if len(candidates) == 1:
            period_types[id(result)] = candidates[0].period_type
            continue
        if not candidates:
            period_types[id(result)] = None
            continue
        current_inputs = {
            key.removeprefix("current."): value
            for key, value in result.evidence.inputs.items()
            if key.startswith("current.")
        }
        if not current_inputs:
            period_types[id(result)] = None
            continue
        matched = [
            statement for statement in candidates if _items_match(statement.items, current_inputs)
        ]
        period_types[id(result)] = matched[0].period_type if len(matched) == 1 else None
    return period_types


def _has_shared_latest_period(
    results: list[MetricResult], metric_ids: tuple[str, ...], period_year: int | None
) -> bool:
    """Return True when two results for one requested metric share the latest period_end.

    Only then can annual and quarterly figures mix, so only then is the
    statement load that recovers each result's period_type needed.
    """
    for metric_id in metric_ids:
        matches = [result for result in results if result.metric_id == metric_id]
        if period_year is not None:
            matches = [result for result in matches if result.period_end.year == period_year]
        if len(matches) < 2:
            continue
        latest_end = max(result.period_end for result in matches)
        if sum(1 for result in matches if result.period_end == latest_end) >= 2:
            return True
    return False


def _latest_result(
    matches: list[MetricResult], period_types: dict[int, str | None] | None
) -> MetricResult:
    """Pick the latest result within one period_type.

    The greatest period_end wins. When annual and quarterly results share
    that date, the annual (full-year) figure wins: the quarterly slice
    for the same date is not the year's figure. Without typing, the first
    result at the latest date wins (the previous behaviour).
    """
    latest_end = max(result.period_end for result in matches)
    at_latest = [result for result in matches if result.period_end == latest_end]
    if period_types is not None:
        types = {period_types.get(id(result)) for result in at_latest}
        if "annual" in types and "quarterly" in types:
            annual = [result for result in at_latest if period_types.get(id(result)) == "annual"]
            if annual:
                return annual[0]
    return at_latest[0]


def _select_results(
    results: list[MetricResult],
    metric_ids: tuple[str, ...],
    period_year: int | None,
    period_types: dict[int, str | None] | None = None,
) -> tuple[list[MetricResult], list[str]]:
    """Pick the latest result per named metric (that year when given).

    Selection stays within one period_type: the latest period wins, and
    an annual and a quarterly result sharing that date resolve to the
    annual (full-year) figure. `period_types` maps each result to its
    statement period_type when known; without it the first result at
    the latest date wins, as before.

    Returns the selected results and the ids with no result at all.
    """
    selected: list[MetricResult] = []
    missing: list[str] = []
    for metric_id in metric_ids:
        matches = [result for result in results if result.metric_id == metric_id]
        if period_year is not None:
            matches = [result for result in matches if result.period_end.year == period_year]
        if not matches:
            missing.append(metric_id)
            continue
        selected.append(_latest_result(matches, period_types))
    return selected, missing


def _answer_metrics(
    db: Session,
    company_id: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
) -> VerifiedExplanation:
    """Answer a metric question from the latest persisted results."""
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )
    period_types = (
        _result_period_types(db, company_id, results)
        if _has_shared_latest_period(results, classification.metric_ids, classification.period_year)
        else None
    )
    selected, missing = _select_results(
        results, classification.metric_ids, classification.period_year, period_types
    )
    if not selected:
        reason = f"no result for {', '.join(missing)} has been saved"
        if classification.period_year is not None:
            reason += f" for {classification.period_year}"
        return _not_available(language, reason=reason)
    draft = draft_builder.draft_for_metrics(language, selected)
    if missing:
        # The "no result" note is a plain (no-claim) statement in the
        # draft, so it is verified like everything else — never text
        # appended to the answer after verification.
        note = templates.not_available_text(
            language, reason=f"no result for {', '.join(missing)} has been saved"
        )
        draft = draft_builder.merge_drafts(draft, draft_builder.draft_for_note(note))
    return _verify(draft, language)


def _answer_findings(
    db: Session,
    company_id: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
) -> VerifiedExplanation:
    """Answer a finding question from the latest persisted findings."""
    try:
        findings = list_latest_findings(db, company_id)
    except RiskDomainError as exc:
        if exc.code == "not_found":
            return _not_available(
                language, reason="no risk findings have been saved for this company yet"
            )
        raise AssistantDomainError(exc.code, exc.status_code) from exc
    if classification.rule_ids:
        findings = [item for item in findings if item.rule_id in classification.rule_ids]
        if not findings:
            return _not_available(
                language,
                reason=f"no finding for {', '.join(classification.rule_ids)} has been saved",
            )
    return _verify(draft_builder.draft_for_findings(language, findings), language)


def _answer_definitions(
    db: Session,
    company_id: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
) -> VerifiedExplanation:
    """Answer a definition question from the named metric's or rule's Evidence.

    A metric definition is its name, id and formula. A rule has no
    machine-readable definition text, so a rule definition is answered
    with its finding (name, reason and Evidence) — the closest available
    wording.
    """
    if classification.rule_ids and not classification.metric_ids:
        return _answer_findings(db, company_id, classification, language)
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )
    period_types = (
        _result_period_types(db, company_id, results)
        if _has_shared_latest_period(results, classification.metric_ids, None)
        else None
    )
    selected, missing = _select_results(results, classification.metric_ids, None, period_types)
    if not selected:
        return _not_available(language, reason=f"no result for {', '.join(missing)} has been saved")
    drafts = [draft_builder.draft_for_definitions(language, selected)]
    if classification.rule_ids:
        try:
            findings = list_latest_findings(db, company_id)
        except RiskDomainError as exc:
            if exc.code != "not_found":
                raise AssistantDomainError(exc.code, exc.status_code) from exc
            findings = []
        findings = [item for item in findings if item.rule_id in classification.rule_ids]
        if findings:
            drafts.append(draft_builder.draft_for_findings(language, findings))
    return _verify(draft_builder.merge_drafts(*drafts), language)


def _latest_persisted_comparison(
    db: Session, company_id: str, peer_ids: list[str]
) -> PeerComparison | None:
    """Return the latest persisted comparison covering `peer_ids`, else None.

    M8 answers metrics and findings from the latest persisted runs, so a
    comparison question reuses the latest persisted comparison when it
    covers exactly the peers that would be compared. Anything else — no
    saved run, or a run for different peers — is compared fresh.
    """
    try:
        persisted = list_latest_comparison(db, company_id)
    except PeerDomainError as exc:
        if exc.code == "not_found":
            return None
        raise AssistantDomainError(exc.code, exc.status_code) from exc
    if set(persisted.peer_company_ids) != set(peer_ids):
        return None
    if not persisted.comparisons:
        return None
    return persisted


def _answer_comparison(
    db: Session,
    company_id: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
    peer_company_ids: list[str] | None,
) -> VerifiedExplanation:
    """Answer a comparison question against named peers, or the first suggested peers."""
    if peer_company_ids:
        peer_ids = list(peer_company_ids)
    else:
        try:
            suggested = suggest_peers(db, company_id)
        except PeerDomainError as exc:
            raise AssistantDomainError(exc.code, exc.status_code) from exc
        peer_ids = [peer.company_id for peer in suggested[:_SUGGESTED_PEER_COUNT]]
    if not peer_ids:
        return _not_available(language, reason="no peer companies are available for comparison")
    comparison = None
    if not peer_company_ids:
        comparison = _latest_persisted_comparison(db, company_id, peer_ids)
    if comparison is None:
        try:
            comparison = compare_peers(db, company_id, peer_ids)
        except PeerDomainError as exc:
            raise AssistantDomainError(exc.code, exc.status_code) from exc
    comparisons = comparison.comparisons
    if classification.metric_ids:
        comparisons = [item for item in comparisons if item.metric_id in classification.metric_ids]
    if not comparisons:
        return _not_available(language, reason="no peer comparison is available")
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )
    # Keep the latest period per metric when the run spans several periods,
    # within one period_type (see _latest_result).
    grouped: dict[str, list[MetricResult]] = {}
    for result in results:
        grouped.setdefault(result.metric_id, []).append(result)
    period_types = (
        _result_period_types(db, company_id, results)
        if _has_shared_latest_period(results, tuple(grouped), None)
        else None
    )
    target_results = {
        metric_id: _latest_result(group, period_types) for metric_id, group in grouped.items()
    }
    return _verify(
        draft_builder.draft_for_comparison(language, comparisons, target_results), language
    )


def _answer_summary(
    db: Session,
    company_id: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
) -> VerifiedExplanation:
    """Answer a summary question from the M6 report: latest period per metric + findings."""
    try:
        report = build_report(db, company_id)
    except ReportDomainError as exc:
        raise AssistantDomainError(exc.code, exc.status_code) from exc
    all_metrics = list(report.metrics.results) if report.metrics.status == "available" else []
    metric_ids = tuple(dict.fromkeys(result.metric_id for result in all_metrics))
    period_types = (
        _result_period_types(db, company_id, all_metrics)
        if all_metrics
        and _has_shared_latest_period(all_metrics, metric_ids, classification.period_year)
        else None
    )
    metric_results, _ = (
        _select_results(all_metrics, metric_ids, classification.period_year, period_types)
        if all_metrics
        else ([], [])
    )
    findings = list(report.findings.findings) if report.findings.status == "available" else []
    if not metric_results and not findings:
        reason = report.metrics.reason or "no figures are available for this company"
        return _not_available(language, reason=reason)
    draft = draft_builder.merge_drafts(
        draft_builder.draft_for_metrics(language, metric_results),
        draft_builder.draft_for_findings(language, findings),
    )
    return _verify(draft, language)


def _answer_question(
    db: Session,
    company_id: str,
    question: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
    peer_company_ids: list[str] | None,
) -> VerifiedExplanation:
    """Answer one classified question (scope guard first, then the intent)."""
    declined = _scope_check(db, company_id, question)
    if declined is not None:
        return _localize(declined, language)
    if classification.intent == "metric":
        return _answer_metrics(db, company_id, classification, language)
    if classification.intent == "finding":
        return _answer_findings(db, company_id, classification, language)
    if classification.intent == "comparison":
        return _answer_comparison(db, company_id, classification, language, peer_company_ids)
    if classification.intent == "definition":
        return _answer_definitions(db, company_id, classification, language)
    if classification.intent == "summary":
        return _answer_summary(db, company_id, classification, language)
    return VerifiedExplanation(
        answer_text=templates.unmatched_text(language),
        mode="deterministic_fallback",
        language=language,
        claims=[],
        cited_evidence=[],
        generated_at=datetime.now(UTC),
    )


def ask_question(
    db: Session,
    user: User,
    company_id: str,
    question: str,
    *,
    language: str | None = None,
    peer_company_ids: list[str] | None = None,
    input_method: InputMethod = "typed",
    speak_answer: bool = False,
) -> AssistantAnswer:
    """Ask one question and save the verified answer to the user's history (FR-12).

    The request is validated before any input is loaded, so a load
    failure is never misreported as 404. If the history save fails the
    ask fails with the standard error — an answer is never returned
    without its saved record.
    """
    resolved_language = _resolve_language(language, user)
    clean_question = question.strip()
    if not clean_question:
        raise AssistantDomainError("validation_error", 422)
    if peer_company_ids is not None and company_id in peer_company_ids:
        raise AssistantDomainError("validation_error", 422)
    if peer_company_ids is not None and len(set(peer_company_ids)) != len(peer_company_ids):
        raise AssistantDomainError("validation_error", 422)
    classification = classify_question(clean_question)
    explanation = _answer_question(
        db, company_id, clean_question, classification, resolved_language, peer_company_ids
    )
    entry = new_history_entry(
        user_id=user.id,
        company_id=company_id,
        question=clean_question,
        input_method=input_method,
        language=resolved_language,
        answer=explanation,
    )
    repository.save_entry(db, entry)
    return AssistantAnswer(
        answer=explanation,
        history_id=entry.id,
        input_method=input_method,
        speak_text=explanation.answer_text if speak_answer else None,
    )


def ask_question_by_voice(
    db: Session,
    user: User,
    company_id: str,
    audio: bytes,
    *,
    language: str | None = None,
    peer_company_ids: list[str] | None = None,
    speech_adapter: SpeechAdapter | None = None,
) -> AssistantAnswer:
    """Ask a spoken question: transcribe, then ask exactly like a typed question (FR-16).

    The transcript goes through the same classification, evidence use,
    claim verification and scope guard as a typed question. The spoken
    answer is the same verified text by construction: `speak_text` is
    taken from the verified answer, never from the adapter — the adapter
    only supplies audio bytes (none from the browser-TTS adapter).

    Without an injected adapter the configured provider is used; when
    voice is unconfigured or the provider fails, the standard bilingual
    ``provider_unavailable`` error (503) is raised and nothing is asked
    or saved. Explicit injection remains for tests.
    """
    _validate_audio(audio)
    adapter = _speech_adapter_or_unavailable(speech_adapter)
    resolved_language = _resolve_language(language, user)
    try:
        transcript = adapter.transcribe(audio, resolved_language)
    except SpeechProviderError as exc:
        logger.warning("Voice transcription failed: %s", exc)
        raise AssistantDomainError("provider_unavailable", 503) from exc
    answer = ask_question(
        db,
        user,
        company_id,
        transcript,
        language=resolved_language,
        peer_company_ids=peer_company_ids,
        input_method="spoken",
        speak_answer=True,
    )
    try:
        spoken = adapter.speak(answer.answer.answer_text, resolved_language)
    except Exception:
        # The verified answer is already saved; speech is best-effort
        # output, so a failed speak still returns the saved answer with
        # no audio (the frontend falls back to speech synthesis).
        logger.warning("Speech synthesis failed for a spoken answer", exc_info=True)
        return answer.model_copy(update={"audio_base64": None})
    return answer.model_copy(update={"audio_base64": spoken.audio_base64})


def list_history(
    db: Session, user: User, *, limit: int = _DEFAULT_HISTORY_LIMIT, offset: int = 0
) -> list[AssistantHistoryEntry]:
    """List one user's history entries, newest first (FR-19.9)."""
    clamped_limit = max(1, min(limit, _MAX_HISTORY_LIMIT))
    clamped_offset = max(0, offset)
    return repository.list_entries(db, user.id, limit=clamped_limit, offset=clamped_offset)


def get_history_entry(db: Session, user: User, entry_id: str) -> AssistantHistoryEntry:
    """Return one history entry, only when it belongs to `user` (FR-19.9)."""
    entry = repository.get_entry(db, user.id, entry_id)
    if entry is None:
        raise AssistantDomainError("not_found", 404)
    return entry


__all__ = [
    "AssistantDomainError",
    "Transcription",
    "ask_question",
    "ask_question_by_voice",
    "get_history_entry",
    "list_history",
    "transcribe_audio",
]
