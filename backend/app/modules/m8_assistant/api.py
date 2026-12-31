"""M8 assistant public Python facade. Other modules import only this file."""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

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
from app.contracts.peers import PeerComparison, PeerMetricComparison
from app.contracts.risk import RiskFinding
from app.modules.m2_validation.api import get_company, list_valid_statements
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
    EvidenceContext,
    ExplainDomainError,
    build_company_summary,
    check_question_scope,
    explain_evidence,
    has_llm_provider,
    result_period_types,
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
from app.modules.m8_assistant.domain import (
    draft_builder,
    premise,
    query_guard,
    standalone,
    templates,
)
from app.modules.m8_assistant.domain.audio_container import (
    detect_audio_extension,
)
from app.modules.m8_assistant.domain.classifier import (
    QuestionClassification,
    classify_question,
)
from app.modules.m8_assistant.domain.conversation import (
    ConversationState,
    ConversationStore,
    TurnOutcome,
    apply_turn,
    follow_up_suggestions,
)
from app.modules.m8_assistant.domain.draft_builder import CitedDraft, LineItemAnswer
from app.modules.m8_assistant.domain.errors import AssistantDomainError
from app.modules.m8_assistant.domain.history import new_history_entry
from app.modules.m8_assistant.domain.history_policy import (
    RetentionDecision,
    export_history,
    retention_decision,
)
from app.modules.m8_assistant.domain.knowledge import load_knowledge_base
from app.modules.m8_assistant.domain.line_items import line_item
from app.modules.m8_assistant.domain.planner import QueryPlan, plan_query
from app.modules.m8_assistant.domain.retrieval import RetrievalContext, search
from app.modules.m8_assistant.domain.tools import (
    ToolContext,
    ToolExecutor,
    ToolHandler,
    ToolInput,
    ToolResult,
)

logger = logging.getLogger(__name__)

_DEFAULT_HISTORY_LIMIT = 20
_MAX_HISTORY_LIMIT = 100


# Peers compared when the request names none: the first suggested peers,
# count = configured minimum eligible peers (config/peers.yaml, D22/D39).
def _suggested_peer_count() -> int:
    from app.core.config import load_domain_config

    value = load_domain_config("peers.yaml").get("min_peers")
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"peers.yaml min_peers must be a positive whole number, got {value!r}")
    return value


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

    Deterministic summary and template text is built in the answer
    language; only the scope decline needs rendering here, since the
    English decline comes from M7's scope guard unchanged.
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
    verified = verify_statements(
        draft.statements,
        draft.evidence,
        draft.findings,
        list(draft.contexts),
        list(draft.periods),
    )
    return _localize(verified, language).model_copy(update={"mode": "deterministic_fallback"})


def _unmatched_explanation(language: AssistantLanguage) -> VerifiedExplanation:
    """Deterministic fallback reply when a question matches no intent or evidence."""
    return VerifiedExplanation(
        answer_text=templates.unmatched_text(language),
        mode="deterministic_fallback",
        language=language,
        claims=[],
        cited_evidence=[],
        generated_at=datetime.now(UTC),
    )


def _contexts_for_draft(
    draft: CitedDraft,
    *,
    metric_results: list[MetricResult] | None = None,
    findings: list[RiskFinding] | None = None,
    comparisons: list[PeerMetricComparison] | None = None,
) -> list[EvidenceContext]:
    """Build M7 EvidenceContext metadata aligned 1:1 with `draft.evidence`."""
    by_metric = {item.metric_id: item for item in (metric_results or [])}
    finding_by_evidence = {id(item.evidence): item for item in (findings or [])}
    comp_by_evidence = {id(item.evidence): item for item in (comparisons or [])}
    comp_by_metric = {item.metric_id: item for item in (comparisons or [])}
    contexts: list[EvidenceContext] = []
    for index, record in enumerate(draft.evidence):
        display_ctx = draft.contexts[index] if index < len(draft.contexts) else None
        metric_id = display_ctx.metric_id if display_ctx is not None else ""
        unit = display_ctx.unit if display_ctx is not None else ""
        currency = display_ctx.currency if display_ctx is not None else ""
        finding = finding_by_evidence.get(id(record))
        if finding is not None:
            period = finding.period_end.isoformat()
            contexts.append(
                EvidenceContext(
                    metric_id=metric_id,
                    metric_name=finding.name,
                    period=period,
                    unit=unit,
                    currency=currency,
                    as_of=period,
                )
            )
            continue
        metric = by_metric.get(metric_id)
        draft_period = draft.periods[index] if index < len(draft.periods) else None
        period = (
            metric.period_end.isoformat()
            if metric is not None
            else (
                draft_period.isoformat()
                if isinstance(draft_period, date)
                else str(draft_period or "")
            )
        )
        metric_name = (
            metric.name if metric is not None else (display_ctx.metric_name if display_ctx else "")
        )
        comp = comp_by_evidence.get(id(record))
        if comp is not None:
            metric_name = f"{comp.name} (peer median)"
        elif record.formula.startswith("minimum of "):
            named = comp_by_metric.get(metric_id)
            metric_name = f"{named.name} (peer minimum)" if named is not None else metric_name
        elif record.formula.startswith("maximum of "):
            named = comp_by_metric.get(metric_id)
            metric_name = f"{named.name} (peer maximum)" if named is not None else metric_name
        contexts.append(
            EvidenceContext(
                metric_id=metric_id,
                metric_name=metric_name,
                period=period,
                unit=unit,
                currency=currency,
                as_of=period,
                period_type=display_ctx.period_type if display_ctx else "",
                issuer=display_ctx.issuer if display_ctx else "",
            )
        )
    return contexts


def _answer_with_llm_or_fallback(
    db: Session,
    company_id: str,
    question: str,
    draft: CitedDraft,
    language: AssistantLanguage,
    *,
    metric_results: list[MetricResult] | None = None,
    findings: list[RiskFinding] | None = None,
    comparisons: list[PeerMetricComparison] | None = None,
) -> VerifiedExplanation:
    """Verify the deterministic draft as fallback, then run M7 LLM when configured."""
    fallback = _verify(draft, language)
    contexts = _contexts_for_draft(
        draft,
        metric_results=metric_results,
        findings=findings,
        comparisons=comparisons,
    )
    return explain_evidence(
        db=db,
        company_id=company_id,
        subject=f"assistant answer for company {company_id}",
        question=question,
        evidence=draft.evidence,
        findings=draft.findings,
        contexts=contexts,
        language=language,
        fallback_explanation=fallback,
        required_notes=draft.required_notes,
    )


def _load_latest_metrics_or_none(db: Session, company_id: str) -> list[MetricResult] | None:
    """Return the latest persisted metric results, or None when no run is saved."""
    try:
        return list_latest_metrics(db, company_id)
    except AnalysisDomainError as exc:
        if exc.code == "not_found":
            return None
        raise AssistantDomainError(exc.code, exc.status_code) from exc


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


def _with_premise_correction(
    draft: CitedDraft, language: AssistantLanguage, contradicted: bool
) -> CitedDraft:
    """Prepend the explicit correction when the question's premise is false.

    The correction is a plain (no-number) statement in the verified
    draft, so the claimed figure is never repeated and the cited
    correct figure — or the not-available line — follows it.
    """
    if not contradicted:
        return draft
    note = draft_builder.draft_for_note(templates.premise_correction_text(language))
    return draft_builder.merge_drafts(note, draft)


def _answer_metrics(
    db: Session,
    company_id: str,
    question: str,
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
        result_period_types(db, company_id, results)
        if _has_shared_latest_period(results, classification.metric_ids, classification.period_year)
        else None
    )
    selected, missing = _select_results(
        results, classification.metric_ids, classification.period_year, period_types
    )
    if not selected:
        reason = "no result for that figure has been saved"
        if classification.period_year is not None:
            reason += f" for {classification.period_year}"
        return _not_available(language, reason=reason)
    draft = draft_builder.draft_for_metrics(language, selected)
    draft = _with_premise_correction(
        draft, language, premise.premise_contradicted(question, selected)
    )
    if missing:
        # The "no result" note is a plain (no-claim) statement in the
        # draft, so it is verified like everything else — never text
        # appended to the answer after verification.
        note = templates.not_available_text(
            language, reason="no result for one of those figures has been saved"
        )
        draft = draft_builder.merge_drafts(draft, draft_builder.draft_for_note(note))
    return _answer_with_llm_or_fallback(
        db, company_id, question, draft, language, metric_results=selected
    )


def _line_item_candidates(
    results: list[MetricResult], key: str, period_year: int | None
) -> list[tuple[MetricResult, Decimal]]:
    """Results whose Evidence inputs report `key` for the period asked.

    The reported line travels in every metric result's Evidence
    inputs (``current.<item>``) for its period, so the value is read
    from verified evidence only — never derived from other lines.
    """
    candidates: list[tuple[MetricResult, Decimal]] = []
    for result in results:
        if period_year is not None and result.period_end.year != period_year:
            continue
        raw = result.evidence.inputs.get(f"current.{key}")
        if raw is None:
            continue
        try:
            candidates.append((result, Decimal(raw)))
        except InvalidOperation:
            continue
    return candidates


def _resolve_line_item(
    results: list[MetricResult],
    key: str,
    period_year: int | None,
    period_types: dict[int, str | None] | None,
) -> LineItemAnswer:
    """Resolve one reported line to its latest verified value, or unavailable.

    The latest period wins; when annual and quarterly results share
    that date with different values, the annual (full-year) figure
    wins, mirroring metric selection. Values that still disagree at
    the latest date fail closed as not available rather than picking
    one. The statement currency is taken from a same-period currency
    metric's unit when one exists; it is never guessed.
    """
    item = line_item(key)
    candidates = _line_item_candidates(results, key, period_year)
    if not candidates:
        return LineItemAnswer(item=item, value=None, period_end=None, source_result=None)
    latest_end = max(result.period_end for result, _ in candidates)
    at_latest = [(r, v) for r, v in candidates if r.period_end == latest_end]
    if len({value for _, value in at_latest}) > 1 and period_types is not None:
        annual = [(r, v) for r, v in at_latest if period_types.get(id(r)) == "annual"]
        if annual:
            at_latest = annual
    if len({value for _, value in at_latest}) > 1:
        return LineItemAnswer(item=item, value=None, period_end=None, source_result=None)
    source_result, value = at_latest[0]
    currency = next(
        (
            result.unit
            for result in results
            if result.period_end == latest_end and len(result.unit) == 3 and result.unit.isalpha()
        ),
        "",
    )
    return LineItemAnswer(
        item=item,
        value=value,
        period_end=latest_end,
        source_result=source_result,
        currency=currency,
    )


def _answer_line_items(
    db: Session,
    company_id: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
    question: str = "",
) -> VerifiedExplanation:
    """Answer a reported-line question (revenue, net income, ...) from Evidence."""
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )

    # Statement typing is only needed when one line has conflicting
    # values at its latest date (annual vs quarterly sharing a date).
    def _conflicts_at_latest(key: str) -> bool:
        candidates = _line_item_candidates(results, key, classification.period_year)
        if not candidates:
            return False
        latest_end = max(result.period_end for result, _ in candidates)
        return len({v for r, v in candidates if r.period_end == latest_end}) > 1

    needs_types = any(_conflicts_at_latest(key) for key in classification.line_item_keys)
    period_types = result_period_types(db, company_id, results) if needs_types else None
    answers = [
        _resolve_line_item(results, key, classification.period_year, period_types)
        for key in classification.line_item_keys
    ]
    draft = draft_builder.draft_for_line_items(language, answers)
    if len(answers) == 1:
        draft = _with_premise_correction(
            draft,
            language,
            premise.line_item_premise_contradicted(question, answers[0].value),
        )
    # Same LLM-or-fallback path as metrics (AUD-030): quota, required
    # premise/missing notes and period-aware verification all apply.
    return _answer_with_llm_or_fallback(db, company_id, question, draft, language)


def _answer_findings(
    db: Session,
    company_id: str,
    question: str,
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
                reason="no finding for that check has been saved",
            )
    draft = draft_builder.draft_for_findings(language, findings)
    return _answer_with_llm_or_fallback(
        db, company_id, question, draft, language, findings=findings
    )


def _answer_definitions(
    db: Session,
    company_id: str,
    question: str,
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
        return _answer_findings(db, company_id, question, classification, language)
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )
    period_types = (
        result_period_types(db, company_id, results)
        if _has_shared_latest_period(results, classification.metric_ids, None)
        else None
    )
    selected, missing = _select_results(results, classification.metric_ids, None, period_types)
    if not selected:
        return _not_available(language, reason="no result for that figure has been saved")
    drafts = [draft_builder.draft_for_definitions(language, selected)]
    findings: list[RiskFinding] = []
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
    merged = draft_builder.merge_drafts(*drafts)
    return _answer_with_llm_or_fallback(
        db, company_id, question, merged, language, metric_results=selected, findings=findings
    )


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
    question: str,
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
        peer_ids = [peer.company_id for peer in suggested[: _suggested_peer_count()]]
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
        result_period_types(db, company_id, results)
        if _has_shared_latest_period(results, tuple(grouped), None)
        else None
    )
    target_results = {
        metric_id: _latest_result(group, period_types) for metric_id, group in grouped.items()
    }
    draft = draft_builder.draft_for_comparison(language, comparisons, target_results)
    return _answer_with_llm_or_fallback(
        db,
        company_id,
        question,
        draft,
        language,
        metric_results=list(target_results.values()),
        comparisons=comparisons,
    )


def _report_evidence_pack(
    db: Session,
    company_id: str,
    period_year: int | None,
) -> tuple[list[MetricResult], list[RiskFinding]]:
    """Load latest annual-preferred metrics and findings from the company report."""
    try:
        report = build_report(db, company_id)
    except ReportDomainError as exc:
        raise AssistantDomainError(exc.code, exc.status_code) from exc
    all_metrics = list(report.metrics.results) if report.metrics.status == "available" else []
    metric_ids = tuple(dict.fromkeys(result.metric_id for result in all_metrics))
    period_types = (
        result_period_types(db, company_id, all_metrics)
        if all_metrics and _has_shared_latest_period(all_metrics, metric_ids, period_year)
        else None
    )
    metric_results, _ = (
        _select_results(all_metrics, metric_ids, period_year, period_types)
        if all_metrics
        else ([], [])
    )
    findings = list(report.findings.findings) if report.findings.status == "available" else []
    return metric_results, findings


def _report_llm_payload(
    metric_results: list[MetricResult],
    findings: list[RiskFinding],
) -> tuple[list[Evidence], list[EvidenceContext]]:
    """Build prompt evidence (computed metrics preferred, plus findings) and contexts."""
    computed = [item for item in metric_results if item.status == "computed"]
    chosen_metrics = computed or metric_results
    evidence = [item.evidence for item in chosen_metrics] + [item.evidence for item in findings]
    contexts = [
        EvidenceContext(
            metric_id=item.metric_id,
            metric_name=item.name,
            period=item.period_end.isoformat(),
            unit=item.unit,
        )
        for item in chosen_metrics
    ] + [
        EvidenceContext(
            metric_name=item.name,
            period=item.period_end.isoformat(),
            as_of=item.period_end.isoformat(),
        )
        for item in findings
    ]
    return evidence, contexts


def _answer_summary(
    db: Session,
    company_id: str,
    question: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
) -> VerifiedExplanation:
    """Answer a summary question with an LLM explanation backed by the plain summary fallback.

    Latest period per metric (annual when statement types are known,
    honouring a year named in the question) plus findings, grouped
    plain sentences with formatted figures and risk findings in plain
    words — built deterministically in M7 and verified here like
    every other draft, never a dump of every metric and period.
    """
    metric_results, findings = _report_evidence_pack(db, company_id, classification.period_year)
    summary = build_company_summary(
        metric_results,
        findings,
        language,
        result_period_types(db, company_id, metric_results),
    )
    if not summary.statements:
        return _not_available(language, reason="no figures are available for this company")
    draft = draft_builder.CitedDraft(
        statements=summary.statements,
        evidence=summary.evidence,
        findings=summary.findings,
        contexts=list(summary.contexts),
        periods=list(summary.periods),
    )
    fallback = _verify(draft, language)
    evidence, contexts = _report_llm_payload(metric_results, findings)
    return explain_evidence(
        db=db,
        company_id=company_id,
        subject=f"assistant summary for company {company_id}",
        question=question,
        evidence=evidence,
        findings=findings,
        contexts=contexts,
        language=language,
        fallback_explanation=fallback,
    )


def _non_stock_explanation(
    category: query_guard.NonStockCategory,
    language: AssistantLanguage,
) -> VerifiedExplanation:
    """Return a clean EN/UR response for greetings, system help, personal, or off-topic queries."""
    if category == "greeting":
        text = templates.greeting_text(language)
        mode: Literal["deterministic_fallback", "scope_declined"] = "deterministic_fallback"
    elif category == "system":
        text = templates.system_help_text(language)
        mode = "deterministic_fallback"
    elif category == "personal":
        text = templates.personal_decline_text(language)
        mode = "scope_declined"
    else:
        text = templates.off_topic_text(language)
        mode = "deterministic_fallback"
    return VerifiedExplanation(
        answer_text=text,
        mode=mode,
        language=language,
        claims=[],
        cited_evidence=[],
        generated_at=datetime.now(UTC),
    )


def _answer_unmatched(
    db: Session,
    company_id: str,
    question: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
) -> VerifiedExplanation:
    """Answer an unmatched stock question via LLM, else unmatched text.

    The fallback is always the unmatched response, never a generic
    company summary (AUD-004): a question the system cannot match
    must not be answered with an unrelated summary dump when the LLM
    is unavailable, exhausted, fails or is blocked.
    """
    fallback = _unmatched_explanation(language)
    if not has_llm_provider():
        return fallback
    metric_results, findings = _report_evidence_pack(db, company_id, classification.period_year)
    evidence, contexts = _report_llm_payload(metric_results, findings)
    return explain_evidence(
        db=db,
        company_id=company_id,
        subject=f"assistant answer for company {company_id}",
        question=question,
        evidence=evidence,
        findings=findings,
        contexts=contexts,
        language=language,
        fallback_explanation=fallback,
    )


def _answer_question(
    db: Session,
    company_id: str,
    question: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
    peer_company_ids: list[str] | None,
) -> VerifiedExplanation:
    """Answer one classified question (guards first, then the intent).

    Scope (advice/prediction/personalised) and the non-stock query
    guard both run before any financial intent routing or evidence
    load (AUD-004), so a personal/off-topic question that happens to
    contain a financial word never reaches a metric/line-item path.
    """
    non_stock = query_guard.classify_non_stock_query(question)
    if non_stock is not None:
        return _non_stock_explanation(non_stock, language)
    declined = _scope_check(db, company_id, question)
    if declined is not None:
        return _localize(declined, language)
    if classification.intent == "metric":
        return _answer_metrics(db, company_id, question, classification, language)
    if classification.intent == "line_item":
        return _answer_line_items(db, company_id, classification, language, question)
    if classification.intent == "finding":
        return _answer_findings(db, company_id, question, classification, language)
    if classification.intent == "comparison":
        return _answer_comparison(
            db, company_id, question, classification, language, peer_company_ids
        )
    if classification.intent == "definition":
        return _answer_definitions(db, company_id, question, classification, language)
    if classification.intent == "summary":
        return _answer_summary(db, company_id, question, classification, language)
    return _answer_unmatched(db, company_id, question, classification, language)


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


def ask_standalone_question(
    db: Session,
    user: User,
    question: str,
    *,
    language: str | None = None,
    company_id: str | None = None,
    peer_company_ids: list[str] | None = None,
    input_method: InputMethod = "typed",
    speak_answer: bool = False,
) -> AssistantAnswer:
    """Ask one question with an optional company (FR-12, FR-19).

    With `company_id` this is exactly the company ask. Without one it
    answers educational, methodology, and product-help questions
    deterministically from the published formula catalogue and risk
    config (`domain/standalone.py`) — no LLM, no company figure, and
    an honest not-available answer for a company-specific question.
    Either way the answer is saved to the asker's history (login is
    required by the router); a standalone row carries a null company.

    Language: an explicit choice wins. Otherwise the question's own
    script decides — Urdu script answers in Urdu, Roman Urdu answers
    in Roman Urdu (stored language "ur") — then the user's preference,
    then English.
    """
    clean_question = question.strip()
    if not clean_question:
        raise AssistantDomainError("validation_error", 422)
    if company_id is not None:
        return ask_question(
            db,
            user,
            company_id,
            clean_question,
            language=language,
            peer_company_ids=peer_company_ids,
            input_method=input_method,
            speak_answer=speak_answer,
        )
    if peer_company_ids:
        # Peers only mean something against a selected company.
        raise AssistantDomainError("validation_error", 422)
    roman = False
    if language is not None:
        resolved_language = _resolve_language(language, user)
    else:
        script = standalone.detect_script(clean_question)
        if script == "roman":
            resolved_language = "ur"
            roman = True
        elif script == "ur":
            resolved_language = "ur"
        else:
            resolved_language = _resolve_language(None, user)
    explanation = standalone.answer_standalone_question(
        clean_question, resolved_language, roman=roman
    )
    entry = new_history_entry(
        user_id=user.id,
        company_id=None,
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


def build_tool_executor(db: Session, user: User) -> ToolExecutor:
    """Allowlisted read-only tools bound to this caller (P07-021..033).

    Handlers are server code over existing module APIs; the planner
    names tools, the executor checks permission on every call.
    News and macro values have no licensed source connected and
    personal research is owner-only history, so those stay honest
    not-available/denied results rather than invented data.
    """
    executor = ToolExecutor()

    def _company_required(tool: str, tool_input: ToolInput) -> ToolResult | None:
        if not tool_input.company_id:
            return ToolResult(tool, "not_available", reason="no company selected")
        return None

    def company_lookup(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        missing = _company_required("company_lookup", tool_input)
        if missing is not None:
            return missing
        company = get_company(db, tool_input.company_id or "")
        return ToolResult(
            "company_lookup",
            "ok",
            {
                "company_id": company.company_id,
                "name": company.name,
                "sector": company.sector,
                "market_code": company.market_code,
            },
        )

    def statements(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        missing = _company_required("statements", tool_input)
        if missing is not None:
            return missing
        rows = list_valid_statements(db, tool_input.company_id or "")
        return ToolResult(
            "statements",
            "ok" if rows else "not_available",
            {
                "periods": [row.period_end.isoformat() for row in rows[: tool_input.limit]],
                "count": len(rows),
            },
        )

    def filings(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        missing = _company_required("filings", tool_input)
        if missing is not None:
            return missing
        rows = list_valid_statements(db, tool_input.company_id or "")
        return ToolResult(
            "filings",
            "ok" if rows else "not_available",
            {
                "filings": [
                    {
                        "filing_type": row.filing_type,
                        "period_end": row.period_end.isoformat(),
                        "filed_at": row.filed_at.date().isoformat(),
                        "reference": row.filing_reference,
                    }
                    for row in rows[: tool_input.limit]
                ]
            },
        )

    def metrics(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        missing = _company_required("metrics", tool_input)
        if missing is not None:
            return missing
        results = list_latest_metrics(db, tool_input.company_id or "")
        wanted = set(tool_input.metric_ids)
        chosen = [r for r in results if not wanted or r.metric_id in wanted]
        return ToolResult(
            "metrics",
            "ok" if chosen else "not_available",
            {
                "metrics": [
                    {
                        "metric_id": r.metric_id,
                        "period_end": r.period_end.isoformat(),
                        "status": r.status,
                        "value": None if r.value is None else str(r.value),
                        "unit": r.unit,
                        "source": r.evidence.source,
                    }
                    for r in chosen[: tool_input.limit]
                ]
            },
        )

    def historical_changes(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        missing = _company_required("historical_changes", tool_input)
        if missing is not None:
            return missing
        results = list_latest_metrics(db, tool_input.company_id or "")
        changes = [
            {
                "metric_id": r.metric_id,
                "period_end": r.period_end.isoformat(),
                "change": str(r.change),
                "direction": r.direction,
            }
            for r in results
            if r.change is not None
        ]
        return ToolResult(
            "historical_changes",
            "ok" if changes else "not_available",
            {"changes": changes[: tool_input.limit]},
        )

    def risk(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        missing = _company_required("risk", tool_input)
        if missing is not None:
            return missing
        findings = list_latest_findings(db, tool_input.company_id or "")
        return ToolResult(
            "risk",
            "ok" if findings else "not_available",
            {
                "findings": [
                    {
                        "rule_id": f.rule_id,
                        "label": f.label,
                        "triggered": f.triggered,
                        "period_end": f.period_end.isoformat(),
                    }
                    for f in findings[: tool_input.limit]
                ]
            },
        )

    def peers(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        missing = _company_required("peers", tool_input)
        if missing is not None:
            return missing
        comparison = list_latest_comparison(db, tool_input.company_id or "")
        return ToolResult(
            "peers",
            "ok",
            {
                "peer_company_ids": comparison.peer_company_ids[: tool_input.limit],
                "metrics_compared": len(comparison.comparisons),
            },
        )

    def screens(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        # No screener engine is released; help text is available, a
        # live screen is honestly not available (never faked).
        return ToolResult(
            "screens",
            "not_available",
            reason="no released screener engine; screener help is in product_help",
        )

    def _knowledge(tool: str, collections: tuple[str, ...]) -> ToolHandler:
        def handler(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
            hits = search(
                load_knowledge_base(),
                tool_input.question,
                RetrievalContext(user_id=user.id, authenticated=True, collections=collections),
                limit=tool_input.limit,
            )
            return ToolResult(
                tool,
                "ok" if hits else "not_available",
                {
                    "entries": [
                        {"id": hit.entry.id, "title": hit.entry.title, "claim": hit.claim}
                        for hit in hits
                    ]
                },
            )

        return handler

    def personal_research(tool_input: ToolInput, _ctx: ToolContext) -> ToolResult:
        entries = list_history(db, user, limit=tool_input.limit)
        return ToolResult(
            "personal_research",
            "ok" if entries else "not_available",
            {"history_ids": [entry.id for entry in entries]},
        )

    executor.register("company_lookup", company_lookup)
    executor.register("statements", statements)
    executor.register("filings", filings)
    executor.register("metrics", metrics)
    executor.register("historical_changes", historical_changes)
    executor.register("risk", risk)
    executor.register("peers", peers)
    executor.register("screens", screens)
    executor.register("product_help", _knowledge("product_help", ("product_workflows",)))
    executor.register(
        "education",
        _knowledge(
            "education",
            ("education", "accounting_definitions", "academic_methods", "peer_methodology"),
        ),
    )
    executor.register("personal_research", personal_research)
    # news / macro_data: deliberately unregistered — no licensed
    # source is connected, so the executor returns not_available.
    return executor


def plan_assistant_query(question: str, *, selected_company_id: str | None = None) -> QueryPlan:
    """The deterministic query plan for one question (P09-018)."""
    return plan_query(question, selected_company_id=selected_company_id)


def apply_conversation_turn(state: ConversationState, question: str) -> TurnOutcome:
    """Apply switch/clear/compare/follow-up/correction to a thread."""
    return apply_turn(state, question)


def assistant_follow_ups(state: ConversationState, language: str = "en") -> tuple[str, ...]:
    """Relevant follow-up suggestions for the carried context."""
    return follow_up_suggestions(state, language)


def history_retention(db: Session, user: User, *, now: datetime | None = None) -> RetentionDecision:
    """Keep/expired split for the caller's own history (P09-027)."""
    entries = repository.list_entries(db, user.id, limit=_MAX_HISTORY_LIMIT)
    return retention_decision(entries, owner_id=user.id, now=now or datetime.now(UTC))


def export_own_history(db: Session, user: User) -> list[dict[str, object]]:
    """Minimised export of the caller's own history only (P10-007)."""
    entries = repository.list_entries(db, user.id, limit=_MAX_HISTORY_LIMIT)
    return export_history(entries, owner_id=user.id)


__all__ = [
    "AssistantDomainError",
    "ConversationState",
    "ConversationStore",
    "QueryPlan",
    "RetentionDecision",
    "ToolContext",
    "ToolExecutor",
    "ToolResult",
    "Transcription",
    "TurnOutcome",
    "apply_conversation_turn",
    "ask_question",
    "ask_question_by_voice",
    "ask_standalone_question",
    "assistant_follow_ups",
    "build_tool_executor",
    "export_own_history",
    "get_history_entry",
    "history_retention",
    "list_history",
    "plan_assistant_query",
    "transcribe_audio",
]
