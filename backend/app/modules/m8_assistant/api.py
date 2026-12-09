"""M8 assistant public Python facade. Other modules import only this file."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.contracts.assistant import (
    AssistantAnswer,
    AssistantHistoryEntry,
    AssistantLanguage,
    InputMethod,
    VerifiedExplanation,
)
from app.contracts.auth import User
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.modules.m3_analysis.api import AnalysisDomainError, list_latest_metrics
from app.modules.m4_risk.api import RiskDomainError, list_latest_findings
from app.modules.m5_peers.api import PeerDomainError, compare_peers, suggest_peers
from app.modules.m6_evidence.api import ReportDomainError, build_report
from app.modules.m7_explain_verify.api import ExplainDomainError, explain_report, verify_statements
from app.modules.m8_assistant import repository
from app.modules.m8_assistant.adapters.fake_speech_adapter import FakeSpeechAdapter
from app.modules.m8_assistant.adapters.speech_adapter import SpeechAdapter
from app.modules.m8_assistant.domain import draft_builder, templates
from app.modules.m8_assistant.domain.classifier import (
    QuestionClassification,
    classify_question,
)
from app.modules.m8_assistant.domain.draft_builder import CitedDraft
from app.modules.m8_assistant.domain.errors import AssistantDomainError
from app.modules.m8_assistant.domain.history import new_history_entry

_DEFAULT_HISTORY_LIMIT = 20
_MAX_HISTORY_LIMIT = 100
# Peers compared when the request names none: the first suggested peers.
# TODO(supervisor): confirm 3 (matches M5 MIN_PEERS, D22; D39).
_SUGGESTED_PEER_COUNT = 3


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
    """Run M7's scope guard via `explain_report`; return the decline when out of scope.

    The guard runs before any load, so an out-of-scope question needs no
    database. An in-scope question also validates the company here: an
    unknown company raises 404 and a company with no validated
    statements raises 422 `insufficient_data`. The generated explanation
    is discarded for in-scope questions — the cost of reusing the guard
    through M7's `api.py` only (D40).
    """
    try:
        guard = explain_report(db, company_id, question=question)
    except ExplainDomainError as exc:
        raise AssistantDomainError(exc.code, exc.status_code) from exc
    if guard.mode == "scope_declined":
        return guard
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


def _select_results(
    results: list[MetricResult],
    metric_ids: tuple[str, ...],
    period_year: int | None,
) -> tuple[list[MetricResult], list[str]]:
    """Pick the latest result per named metric (that year when given).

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
        selected.append(max(matches, key=lambda result: result.period_end))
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
    selected, missing = _select_results(
        results, classification.metric_ids, classification.period_year
    )
    if not selected:
        reason = f"no result for {', '.join(missing)} has been saved"
        if classification.period_year is not None:
            reason += f" for {classification.period_year}"
        return _not_available(language, reason=reason)
    verified = _verify(draft_builder.draft_for_metrics(language, selected), language)
    if missing:
        note = templates.not_available_text(
            language, reason=f"no result for {', '.join(missing)} has been saved"
        )
        verified = verified.model_copy(update={"answer_text": f"{verified.answer_text} {note}"})
    return verified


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
    selected, missing = _select_results(results, classification.metric_ids, None)
    if not selected:
        return _not_available(
            language, reason=f"no result for {', '.join(missing)} has been saved"
        )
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
        return _not_available(
            language, reason="no peer companies are available for comparison"
        )
    try:
        comparison = compare_peers(db, company_id, peer_ids)
    except PeerDomainError as exc:
        raise AssistantDomainError(exc.code, exc.status_code) from exc
    comparisons = comparison.comparisons
    if classification.metric_ids:
        comparisons = [
            item for item in comparisons if item.metric_id in classification.metric_ids
        ]
    if not comparisons:
        return _not_available(language, reason="no peer comparison is available")
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )
    # Keep the latest period per metric when the run spans several periods.
    target_results: dict[str, MetricResult] = {}
    for result in results:
        current = target_results.get(result.metric_id)
        if current is None or result.period_end > current.period_end:
            target_results[result.metric_id] = result
    return _verify(
        draft_builder.draft_for_comparison(language, comparisons, target_results), language
    )


def _answer_summary(
    db: Session, company_id: str, language: AssistantLanguage
) -> VerifiedExplanation:
    """Answer a summary question from the M6 report: one line per metric and finding."""
    try:
        report = build_report(db, company_id)
    except ReportDomainError as exc:
        raise AssistantDomainError(exc.code, exc.status_code) from exc
    metric_results = list(report.metrics.results) if report.metrics.status == "available" else []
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
        return _answer_summary(db, company_id, language)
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
    only supplies audio bytes (none from the fake).
    """
    adapter = speech_adapter if speech_adapter is not None else FakeSpeechAdapter()
    resolved_language = _resolve_language(language, user)
    transcript = adapter.transcribe(audio, resolved_language)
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
    spoken = adapter.speak(answer.answer.answer_text, resolved_language)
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
    "ask_question",
    "ask_question_by_voice",
    "get_history_entry",
    "list_history",
]
