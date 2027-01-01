"""M8 assistant public Python facade. Other modules import only this file."""

import logging
import re
from dataclasses import dataclass
from dataclasses import replace as _replace
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.contracts.assistant import (
    AssistantAnswer,
    AssistantHistoryEntry,
    AssistantLanguage,
    ClaimCheckResult,
    ConversationContext,
    InputMethod,
    VerifiedExplanation,
)
from app.contracts.auth import User
from app.contracts.canonical import FinancialStatement
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerComparison, PeerMetricComparison
from app.contracts.risk import RiskFinding
from app.core.evidence_links import resolve_source_link
from app.core.plain_format import format_plain_number
from app.modules.m2_validation.api import (
    ValidationDomainError,
    find_company_by_ticker,
    get_company,
    list_valid_statements,
)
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
    reconcile_profit_change,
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
    concepts,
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
    deletable_entry_ids,
    export_history,
    retention_decision,
)
from app.modules.m8_assistant.domain.knowledge import load_knowledge_base
from app.modules.m8_assistant.domain.line_items import line_item
from app.modules.m8_assistant.domain.planner import QueryPlan, detect_expertise, plan_query
from app.modules.m8_assistant.domain.retrieval import (
    RetrievalContext,
    bounded_claim,
    search,
)
from app.modules.m8_assistant.domain.tools import (
    ToolContext,
    ToolExecutor,
    ToolHandler,
    ToolInput,
    ToolResult,
)
from app.modules.m8_assistant.domain.topics import Topic, detect_topic
from app.modules.m8_assistant.models import AssistantConversationRow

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
    language: AssistantLanguage,
    reason: str = "",
    evidence: list[Evidence] | None = None,
    *,
    roman: bool = False,
) -> VerifiedExplanation:
    """A not-available answer in the requested language/script, never a guess."""
    cited: list[Evidence] = list(evidence) if evidence is not None else []
    return VerifiedExplanation(
        answer_text=templates.not_available_text(language, reason, roman=roman),
        mode="deterministic_fallback",
        language=language,
        claims=[],
        cited_evidence=cited,
        generated_at=datetime.now(UTC),
    )


def _localize(
    explanation: VerifiedExplanation,
    language: AssistantLanguage,
    *,
    roman: bool = False,
) -> VerifiedExplanation:
    """Set the answer language, rendering the Urdu decline when declined.

    Deterministic summary and template text is built in the answer
    language; only the scope decline needs rendering here, since the
    English decline comes from M7's scope guard unchanged. A Roman
    Urdu question gets the Roman Urdu decline, never Urdu script.
    """
    if explanation.mode == "scope_declined" and (language == "ur" or roman):
        return explanation.model_copy(
            update={
                "language": "ur",
                "answer_text": templates.decline_text("ur", roman=roman),
            }
        )
    return explanation.model_copy(update={"language": language})


def _scope_check(
    db: Session, company_id: str, question: str, *, scope_checked: bool = False
) -> VerifiedExplanation | None:
    """Run M7's keyword scope guard directly; return the decline when out of scope.

    The guard runs before any load, so an out-of-scope question needs no
    database and no report build. An in-scope question also validates
    the company here: an unknown company raises 404 and a company with
    no validated statements raises 422 `insufficient_data`.
    """
    declined = None if scope_checked else check_question_scope(question)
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


def _unmatched_explanation(
    language: AssistantLanguage, *, roman: bool = False
) -> VerifiedExplanation:
    """Deterministic fallback reply when a question matches no intent or evidence."""
    return VerifiedExplanation(
        answer_text=templates.unmatched_text(language, roman=roman),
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


def _pick_period_pool(
    candidates: list[MetricResult],
    period_types: dict[int, str | None] | None,
    period_type: str | None,
) -> list[MetricResult]:
    """The candidates eligible under the requested period type.

    An explicit annual/quarterly request only ever draws from that
    type: a quarterly slice never answers a full-year question and
    the annual figure never answers a latest-quarter question. When
    no candidate is typed at all the type cannot be disproved, so
    all stay eligible. Unspecified prefers the annual (full-year)
    figure whenever one exists — a later quarterly slice must not
    corrupt the annual answer — and falls back to whatever exists
    for a company with only quarterly data.
    """
    if period_types is None:
        return candidates
    typed = {period_types.get(id(result)) for result in candidates}
    if period_type is not None:
        pool = [r for r in candidates if period_types.get(id(r)) == period_type]
        if pool:
            return pool
        return [] if typed - {None} else candidates
    annual = [r for r in candidates if period_types.get(id(r)) == "annual"]
    return annual or candidates


def _latest_result(
    matches: list[MetricResult],
    period_types: dict[int, str | None] | None,
    period_type: str | None = None,
) -> MetricResult | None:
    """Pick the latest result within the requested period type.

    The greatest period_end wins inside the eligible pool (see
    `_pick_period_pool`); None when the requested type has no result.
    """
    pool = _pick_period_pool(matches, period_types, period_type)
    if not pool:
        return None
    latest_end = max(result.period_end for result in pool)
    return next(result for result in pool if result.period_end == latest_end)


def _select_results(
    results: list[MetricResult],
    metric_ids: tuple[str, ...],
    period_year: int | None,
    period_types: dict[int, str | None] | None = None,
    period_type: str | None = None,
    period_month: int | None = None,
) -> tuple[list[MetricResult], list[str]]:
    """Pick the latest result per named metric (that year when given).

    Selection honours the requested period type and otherwise
    prefers the annual figure (see `_pick_period_pool`), so a
    quarterly result with a later period_end never replaces the
    full-year answer. Returns the selected results and the ids with
    no eligible result.
    """
    selected: list[MetricResult] = []
    missing: list[str] = []
    for metric_id in metric_ids:
        matches = [result for result in results if result.metric_id == metric_id]
        if period_year is not None:
            matches = [result for result in matches if result.period_end.year == period_year]
        if period_month is not None:
            # An explicit month selects that period end exactly: a
            # June quarter is never answered from December.
            matches = [result for result in matches if result.period_end.month == period_month]
        picked = _latest_result(matches, period_types, period_type) if matches else None
        if picked is None:
            missing.append(metric_id)
            continue
        selected.append(picked)
    return selected, missing


def _period_types_if_needed(
    db: Session,
    company_id: str,
    results: list[MetricResult],
    metric_ids: tuple[str, ...],
    period_year: int | None,
    period_type: str | None,
    period_month: int | None = None,
) -> dict[int, str | None] | None:
    """Statement typing only when selection could actually mix types.

    One candidate per metric (or an explicit type with candidates to
    check) decides: a single result answers without the statement
    load, as before; several periods or an explicit annual/quarterly
    request need each result's type.
    """
    for metric_id in metric_ids:
        matches = [r for r in results if r.metric_id == metric_id]
        if period_year is not None:
            matches = [r for r in matches if r.period_end.year == period_year]
        if period_month is not None:
            matches = [r for r in matches if r.period_end.month == period_month]
        if len(matches) > 1 or (period_type is not None and matches):
            return result_period_types(db, company_id, results)
    return None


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
    *,
    roman: bool = False,
) -> VerifiedExplanation:
    """Answer a metric question from the latest persisted results."""
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language,
            reason="no metric results have been saved for this company yet",
            roman=roman,
        )
    period_types = _period_types_if_needed(
        db,
        company_id,
        results,
        classification.metric_ids,
        classification.period_year,
        classification.period_type,
        classification.period_month,
    )
    selected, missing = _select_results(
        results,
        classification.metric_ids,
        classification.period_year,
        period_types,
        classification.period_type,
        classification.period_month,
    )
    if not selected:
        reason = "no result for that figure has been saved"
        if classification.period_year is not None:
            reason += f" for {classification.period_year}"
        return _not_available(language, reason=reason)
    # Semantic guard: evidence for a different metric than the one
    # asked about must fail, however valid its source is.
    if any(
        not concepts.evidence_matches_concept(result.metric_id, metric_id=result.metric_id)
        or result.metric_id not in classification.metric_ids
        for result in selected
    ):
        return _not_available(
            language, reason="the retrieved evidence does not match the figure asked about"
        )
    roman = roman or standalone.detect_script(question) == "roman"
    draft = draft_builder.draft_for_metrics("roman" if roman else language, selected)
    if len(selected) == 1 and concepts.has_possessive_value_wording(question):
        # "What is my net margin?" names the selected company and shows
        # the verified inputs behind the value (120 / 1,000), each as
        # its own cited figure.
        label = _company_label(db, company_id)
        workings = draft_builder.draft_for_value_workings(
            "roman" if roman else language, selected[0], company_label=label or ""
        )
        if workings is not None:
            draft = draft_builder.merge_drafts(workings, draft)
    draft = _with_premise_correction(
        draft, language, premise.premise_contradicted(question, selected)
    )
    expertise_note = templates.expertise_text(
        language, detect_expertise(question), selected[0].metric_id, roman=roman
    )
    if expertise_note:
        # Same figure, same citation; only the explanation depth
        # changes between student and analyst wording.
        draft = draft_builder.merge_drafts(draft, draft_builder.draft_for_note(expertise_note))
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
    results: list[MetricResult],
    key: str,
    period_year: int | None,
    period_month: int | None = None,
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
        if period_month is not None and result.period_end.month != period_month:
            continue
        if key == "earnings_per_share":
            # EPS is the one derived per-share figure: net income over
            # shares outstanding, both from the same verified result
            # (the P/E formula's own definition). Missing either input
            # stays not available; nothing is estimated.
            income = result.evidence.inputs.get("current.net_income")
            shares = result.evidence.inputs.get("current.shares_outstanding")
            if income is None or shares is None:
                continue
            try:
                share_count = Decimal(shares)
                if share_count == 0:
                    continue
                candidates.append((result, Decimal(income) / share_count))
            except InvalidOperation:
                continue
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
    period_type: str | None = None,
    period_month: int | None = None,
) -> LineItemAnswer:
    """Resolve one reported line to its latest verified value, or unavailable.

    Selection mirrors metric selection: the requested period type
    only, otherwise the annual figure preferred over a later
    quarterly slice. Values that still disagree at the latest
    eligible date fail closed as not available rather than picking
    one. The statement currency is taken from a same-period currency
    metric's unit when one exists; it is never guessed.
    """
    item = line_item(key)
    candidates = _line_item_candidates(results, key, period_year, period_month)
    if not candidates:
        return LineItemAnswer(item=item, value=None, period_end=None, source_result=None)
    eligible = {
        id(result)
        for result in _pick_period_pool(
            [result for result, _ in candidates], period_types, period_type
        )
    }
    candidates = [(r, v) for r, v in candidates if id(r) in eligible]
    if not candidates:
        return LineItemAnswer(item=item, value=None, period_end=None, source_result=None)
    latest_end = max(result.period_end for result, _ in candidates)
    at_latest = [(r, v) for r, v in candidates if r.period_end == latest_end]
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
    *,
    roman: bool = False,
) -> VerifiedExplanation:
    """Answer a reported-line question (revenue, net income, ...) from Evidence."""
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )

    period_types = result_period_types(db, company_id, results)
    answers = [
        _resolve_line_item(
            results,
            key,
            classification.period_year,
            period_types,
            classification.period_type,
            classification.period_month,
        )
        for key in classification.line_item_keys
    ]
    # Quarterly cash-flow duration: a reported quarterly line whose
    # recorded duration/bounds do not prove one standalone quarter is
    # honestly unavailable for that reason — never relabelled as the
    # quarter and never replaced by the cash balance. With a recorded
    # quarterly duration or one-quarter bounds the value resolves
    # above through the metric Evidence inputs.
    if classification.period_type == "quarterly" and any(
        answer.value is None
        and answer.item.key
        in (
            "operating_cash_flow",
            "capital_expenditure",
            "depreciation_and_amortisation",
            "dividends_paid",
        )
        for answer in answers
    ):
        try:
            statements = list_valid_statements(db, company_id)
        except Exception:
            statements = []
        reported = any(
            row.period_type == "quarterly"
            and (
                classification.period_year is None
                or row.period_end.year == classification.period_year
            )
            and (
                classification.period_month is None
                or row.period_end.month == classification.period_month
            )
            and any(answer.value is None and answer.item.key in row.items for answer in answers)
            for row in statements
        )
        if reported:
            effective_roman = roman or standalone.detect_script(question) == "roman"
            return _not_available(
                language,
                reason=templates.plain_reason(
                    "roman" if effective_roman else language,
                    "quarterly cash-flow duration is not recorded",
                ),
                roman=effective_roman,
            )
    # Semantic guard: a reported line's evidence must carry that line
    # (EPS: both of its verified inputs).
    for answer in answers:
        if answer.value is not None and answer.source_result is not None:
            inputs = answer.source_result.evidence.inputs
            matches = concepts.evidence_matches_concept(
                answer.item.key, evidence_inputs=inputs
            ) or (
                answer.item.key == "earnings_per_share"
                and "current.net_income" in inputs
                and "current.shares_outstanding" in inputs
            )
            if not matches:
                return _not_available(
                    language,
                    reason="the retrieved evidence does not match the figure asked about",
                )
    roman = roman or standalone.detect_script(question) == "roman"
    draft = draft_builder.draft_for_line_items("roman" if roman else language, answers)
    if len(answers) == 2 and concepts.wants_numeric_difference(question):
        # Both figures and their gap: the difference is deterministic
        # arithmetic on the two reported values of the same
        # period/filing, never a third substituted figure.
        difference = draft_builder.draft_for_line_item_difference(
            "roman" if roman else language, answers[0], answers[1]
        )
        if difference is not None:
            draft = draft_builder.merge_drafts(draft, difference)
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
    educational = standalone.answer_educational_question(
        question,
        language,
        roman=standalone.detect_script(question) == "roman",
        company_selected=True,
    )
    if educational is not None:
        return educational
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )
    period_types = result_period_types(db, company_id, results)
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
    *,
    roman: bool = False,
) -> VerifiedExplanation:
    """Answer a comparison question against named peers, or the first suggested peers.

    A Roman Urdu peer question answers in Roman Urdu (script is
    part of the answer), with every median/range line labelled by
    its metric name in that language.
    """
    if peer_company_ids:
        peer_ids = list(peer_company_ids)
    else:
        try:
            suggested = suggest_peers(db, company_id)
        except PeerDomainError as exc:
            raise AssistantDomainError(exc.code, exc.status_code) from exc
        peer_ids = [peer.company_id for peer in suggested[: _suggested_peer_count()]]
    if not peer_ids:
        return _not_available(
            language, reason="no peer companies are available for comparison", roman=roman
        )
    comparison = None
    if not peer_company_ids and classification.period_type is None:
        persisted = _latest_persisted_comparison(db, company_id, peer_ids)
        # A persisted run with nothing comparable may predate the
        # annual-anchor fix (a later quarter collapsed it); recompute
        # rather than repeat a collapsed comparison. An explicit
        # annual/quarterly request always computes for that type.
        if persisted is not None and any(
            item.status == "comparable" for item in persisted.comparisons
        ):
            comparison = persisted
    if comparison is None:
        try:
            comparison = compare_peers(
                db, company_id, peer_ids, period_type=classification.period_type
            )
        except PeerDomainError as exc:
            if exc.code == "insufficient_data" and classification.period_type is not None:
                return _not_available(
                    language,
                    reason="no statement of the requested period type is saved "
                    "for this company yet",
                    roman=roman or standalone.detect_script(question) == "roman",
                )
            raise AssistantDomainError(exc.code, exc.status_code) from exc
    comparisons = comparison.comparisons
    if classification.metric_ids:
        comparisons = [item for item in comparisons if item.metric_id in classification.metric_ids]
    if not comparisons:
        return _not_available(language, reason="no peer comparison is available", roman=roman)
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
    period_types = result_period_types(db, company_id, results)
    target_results = {
        metric_id: picked
        for metric_id, group in grouped.items()
        if (picked := _latest_result(group, period_types, classification.period_type)) is not None
    }
    draft = draft_builder.draft_for_comparison(
        "roman" if roman else language, comparisons, target_results
    )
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
    period_types = result_period_types(db, company_id, all_metrics) if all_metrics else None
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
    *,
    roman: bool = False,
) -> VerifiedExplanation:
    """Answer an unmatched stock question via LLM, else unmatched text.

    The fallback is always the unmatched response, never a generic
    company summary (AUD-004): a question the system cannot match
    must not be answered with an unrelated summary dump when the LLM
    is unavailable, exhausted, fails or is blocked.
    """
    fallback = _unmatched_explanation(
        language, roman=roman or standalone.detect_script(question) == "roman"
    )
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


# Topic -> (reported line keys, metric ids) composed into one answer.
_TOPIC_PARTS: dict[Topic, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "debt": (
        ("interest_bearing_debt", "long_term_debt", "short_term_debt"),
        ("MET-011", "MET-012", "MET-013"),
    ),
    "cash_flow": (
        ("capital_expenditure", "investing_cash_flow", "financing_cash_flow"),
        ("MET-014", "MET-015", "MET-016"),
    ),
    "dividends": (("dividends_per_share", "dividends_paid"), ("MET-023",)),
    "valuation": ((), ("MET-020", "MET-021", "MET-022", "MET-023")),
    "profit": (("net_income", "operating_income"), ("MET-005", "MET-002")),
    "sources": ((), ()),
}


def _answer_topic(
    db: Session,
    company_id: str,
    question: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
    topic: Topic,
    *,
    roman: bool = False,
) -> VerifiedExplanation:
    """Answer one whole-topic company question from verified evidence.

    Debt, cash flow, dividends, valuation and profit each compose
    their own reported lines plus their own metrics, so the six
    answers are distinct in substance, not one paragraph with the
    heading changed (P09-035). Sources names the filing every figure
    traces to. A missing line or metric stays not available in the
    answer; nothing is derived or totalled by guess.
    """
    roman = roman or standalone.detect_script(question) == "roman"
    draft_language = "roman" if roman else language
    intro = templates.topic_text(language, topic, roman=roman)
    if topic == "sources":
        return _answer_sources(db, company_id, language, intro)
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )
    line_keys, metric_ids = _TOPIC_PARTS[topic]
    drafts: list[CitedDraft] = [draft_builder.draft_for_note(intro)]
    period_types = result_period_types(db, company_id, results)
    if line_keys:
        answers = [
            _resolve_line_item(
                results,
                key,
                classification.period_year,
                period_types,
                classification.period_type,
                classification.period_month,
            )
            for key in line_keys
        ]
        drafts.append(draft_builder.draft_for_line_items(draft_language, answers))
    selected, _missing = _select_results(
        results,
        metric_ids,
        classification.period_year,
        period_types,
        classification.period_type,
        classification.period_month,
    )
    if selected:
        drafts.append(draft_builder.draft_for_metrics(draft_language, selected))
    expertise_note = templates.expertise_text(
        language,
        detect_expertise(question),
        selected[0].metric_id if selected else "",
        roman=roman,
    )
    if expertise_note:
        drafts.append(draft_builder.draft_for_note(expertise_note))
    if topic == "cash_flow":
        drafts.append(
            draft_builder.draft_for_note(
                templates.standalone_text(language, "cash_flow_topic_note", roman=roman)
            )
        )
    drafts.append(draft_builder.draft_for_note(templates.uncertainty_text(language, roman=roman)))
    draft = draft_builder.merge_drafts(*drafts)
    return _answer_with_llm_or_fallback(
        db, company_id, question, draft, language, metric_results=selected
    )


def _answer_sources(
    db: Session, company_id: str, language: AssistantLanguage, intro: str
) -> VerifiedExplanation:
    """Name the filing behind this company's figures (P09-035 sources).

    The latest validated annual statement is the source of record:
    provider, filing reference, period and filed date, bound as
    Evidence. No source is invented when no statement is stored.
    """
    try:
        statements = list_valid_statements(db, company_id)
    except Exception:
        return _not_available(language, reason="validated statements are not available")
    if not statements:
        return _not_available(language, reason="no validated filing is stored for this company")
    annual = [row for row in statements if row.period_type == "annual"] or list(statements)
    latest = max(annual, key=lambda row: (row.period_end, row.filed_at))
    if language == "ur":
        lines = [
            intro,
            f"ماخذ: {latest.provider}۔ فائلنگ: {latest.filing_reference}۔ "
            f"مدت اختتام: {latest.period_end.isoformat()}۔ "
            f"دائر ہونے کی تاریخ: {latest.filed_at.date().isoformat()}۔ "
            f"کرنسی: {latest.currency}۔",
        ]
    else:
        lines = [
            intro,
            f"Source: {latest.provider}. Filing: {latest.filing_reference}. "
            f"Period ended: {latest.period_end.isoformat()}. "
            f"Filed: {latest.filed_at.date().isoformat()}. "
            f"Currency: {latest.currency}.",
        ]
    evidence = Evidence(
        source=latest.provider or "validated filing",
        filing_or_field=latest.filing_reference,
        formula="source filing for the stored figures",
        inputs={
            "period_end": latest.period_end.isoformat(),
            "filed_at": latest.filed_at.date().isoformat(),
            "currency": latest.currency,
            "filing_type": latest.filing_type,
        },
        timestamp=datetime.now(UTC),
        version="1.0.0",
        result=latest.filing_reference,
        output_label="provider_retrieved",
    )
    return VerifiedExplanation(
        answer_text="\n".join(lines),
        mode="deterministic_fallback",
        language=language,
        claims=[
            ClaimCheckResult(
                claim_text=line,
                supported=True,
                supporting_evidence_index=0,
                reason="bound to the stored source filing",
            )
            for line in lines
        ],
        cited_evidence=[evidence],
        generated_at=datetime.now(UTC),
    )


def _answer_source_of_value(
    db: Session,
    company_id: str,
    question: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
) -> VerifiedExplanation:
    """Where a stated figure came from: field, period, filing, source.

    The locator is the stored filing reference; a reference that does
    not resolve to a permitted source link is shown as a locator with
    the reason, never dressed as a link. Synthetic references are
    never presented as genuine filings.
    """
    roman = standalone.detect_script(question) == "roman"
    results = _load_latest_metrics_or_none(db, company_id)
    if not results:
        return _not_available(
            language, reason="no metric results have been saved for this company yet"
        )
    if classification.line_item_keys:
        key = classification.line_item_keys[0]
        answer = _resolve_line_item(
            results,
            key,
            classification.period_year,
            result_period_types(db, company_id, results),
            classification.period_type,
            classification.period_month,
        )
        if answer.value is None or answer.period_end is None or answer.source_result is None:
            return _not_available(
                language, reason="that figure was not reported for the period checked"
            )
        item = answer.item
        evidence_record = answer.source_result.evidence
        name = item.label("en" if roman else language)
        field = evidence_record.inputs.get(f"current.{key}_source") or name
        formula = ""
        period_end = answer.period_end
        value_text = templates.line_item_value_line(
            "roman" if roman else language, item, period_end, answer.value, answer.currency
        )
    else:
        selected, _missing = _select_results(
            results,
            classification.metric_ids,
            classification.period_year,
            result_period_types(db, company_id, results),
            classification.period_type,
            classification.period_month,
        )
        if not selected:
            return _not_available(language, reason="no result for that figure has been saved")
        result = selected[0]
        evidence_record = result.evidence
        name = templates.metric_label(language, result.metric_id, result.name)
        # Plain figure name only: the internal catalogue code
        # must never appear in visible answer text.
        field = name
        formula = templates.plain_formula(evidence_record.formula)
        period_end = result.period_end
        value_text = templates.metric_value_line(language, result)
    filing_reference = evidence_record.filing_or_field
    source = templates.plain_source(evidence_record.source)
    try:
        issuer_id = get_company(db, company_id).external_ids.get("sec_cik", "")
    except Exception:
        issuer_id = ""
    source_url, link_status, link_reason = resolve_source_link(
        provider=evidence_record.source,
        filing_reference=filing_reference,
        issuer_id=issuer_id,
    )
    resolvable = bool(source_url)
    if classification.line_item_keys:
        template_key = "source_of_value" if resolvable else "source_of_value_unresolved"
    else:
        template_key = "source_of_metric" if resolvable else "source_of_metric_unresolved"
    text = templates.standalone_text(language, template_key, roman=roman).format(
        name=name,
        field=field,
        formula=formula,
        period_end=period_end.isoformat(),
        filing_reference=filing_reference,
        source=source,
    )
    evidence = Evidence(
        source=evidence_record.source,
        filing_or_field=filing_reference,
        formula="source locator for the reported figure",
        inputs={
            "field": field,
            "period_end": period_end.isoformat(),
            "link_status": link_status,
        },
        timestamp=datetime.now(UTC),
        version=evidence_record.version,
        result=filing_reference,
        output_label="provider_retrieved",
        source_url=source_url,
        link_status=link_status,
        link_reason=link_reason,
    )
    lines = [value_text, text]
    return VerifiedExplanation(
        answer_text="\n".join(lines),
        mode="deterministic_fallback",
        language=language,
        claims=[
            ClaimCheckResult(
                claim_text=line,
                supported=True,
                supporting_evidence_index=0,
                reason="bound to the stored filing locator",
            )
            for line in lines
        ],
        cited_evidence=[evidence],
        generated_at=datetime.now(UTC),
    )


def _answer_question_inner(
    db: Session,
    company_id: str,
    question: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
    peer_company_ids: list[str] | None,
    tool_results: list[ToolResult] | None = None,
    scope_checked: bool = False,
    roman: bool = False,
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
    try:
        declined = _scope_check(db, company_id, question, scope_checked=scope_checked)
    except AssistantDomainError as exc:
        if exc.code != "insufficient_data":
            raise
        # A known company with no validated statements gets an
        # assistant answer naming the prerequisite, not a bare 422.
        # (Unknown company stays 404.)
        return _not_available(
            language,
            reason=(
                "no validated statements have been saved for this company yet; "
                "a validated filing is needed before its figures can be answered"
            ),
        )
    roman = roman or standalone.detect_script(question) == "roman"
    if declined is not None:
        return _localize(declined, language, roman=roman)
    lowered_question = question.lower()
    if "psx" in lowered_question or "pakistan stock exchange" in lowered_question:
        return VerifiedExplanation(
            answer_text=templates.standalone_text(
                language, "standalone_psx_not_available", roman=roman
            ),
            mode="deterministic_fallback",
            language=language,
            claims=[],
            cited_evidence=[],
            generated_at=datetime.now(UTC),
        )
    if classification.answer_kind == "clarification":
        # Derived-figure gate: clarify, never an ingredient line and
        # never retrieved general text standing in for the figure.
        return VerifiedExplanation(
            answer_text=templates.standalone_text(language, "derived_clarification", roman=roman),
            mode="deterministic_fallback",
            language=language,
            claims=[],
            cited_evidence=[],
            generated_at=datetime.now(UTC),
        )
    if classification.intent in ("metric", "line_item", "comparison") and any(
        phrase in lowered_question
        for phrase in (
            "next year",
            "following year",
            "agla saal",
            "aglay saal",
            "اگلے سال",
            "آئندہ سال",
        )
    ):
        # A future period has not been reported; say so plainly
        # instead of "not reported for the period checked" and never
        # predict the figure.
        return _not_available(
            language,
            reason=(
                "that future period has not been reported yet, and figures are not predicted here"
            ),
            roman=roman,
        )
    if _is_profit_change_question(question):
        return _answer_profit_reconciliation(db, company_id, classification, language, question)
    if classification.answer_kind == "source_of_value":
        return _answer_source_of_value(db, company_id, question, classification, language)
    topic = detect_topic(question)
    if topic is not None and classification.intent == "unmatched":
        # A whole-topic question ("how much debt", "does it pay
        # dividends", "show the sources") gets its own evidence-bound
        # answer, never a generic knowledge paragraph (P09-035). A
        # named metric keeps the metric path below.
        return _answer_topic(db, company_id, question, classification, language, topic, roman=roman)
    amount_question = any(
        word in lowered_question
        for word in ("how much", "how many", "kitna", "kitni", "کتنا", "کتنی")
    )
    company_figure_question = classification.intent == "unmatched" and (
        amount_question
        or classification.period_year is not None
        or classification.period_type is not None
        or any(
            word in lowered_question
            for word in ("its ", "this company", "the company", "is company", "اس کمپنی")
        )
    )
    if (
        classification.intent in ("definition", "unmatched")
        and not classification.metric_ids
        and not amount_question
        and not company_figure_question
    ):
        # An amount question about this company is a value question:
        # retrieved education text must never stand in for its figure
        # (or for an honest not-available).
        knowledge = _knowledge_answer(tool_results or [], language, roman=roman)
        if knowledge is not None:
            return knowledge
    if classification.intent == "metric":
        return _answer_metrics(db, company_id, question, classification, language, roman=roman)
    if classification.intent == "line_item":
        return _answer_line_items(db, company_id, classification, language, question, roman=roman)
    if classification.intent == "finding":
        return _answer_findings(db, company_id, question, classification, language)
    if classification.intent == "comparison":
        return _answer_comparison(
            db, company_id, question, classification, language, peer_company_ids, roman=roman
        )
    if classification.intent == "definition":
        return _answer_definitions(db, company_id, question, classification, language)
    if classification.intent == "summary":
        return _answer_summary(db, company_id, question, classification, language)
    return _answer_unmatched(db, company_id, question, classification, language, roman=roman)


def _script_match(
    explanation: VerifiedExplanation, question: str, *, roman: bool = False
) -> VerifiedExplanation:
    """Roman Urdu question, Roman Urdu answer — never Urdu script.

    Draft answers already render Roman; this catches the plain
    not-available/unmatched fallbacks built deep in a path that only
    received the stored language ("ur"). Only claim-free fallback
    text is replaced, so no verified figure or citation is touched.
    """
    if not roman and standalone.detect_script(question) != "roman":
        return explanation
    if explanation.claims or not re.search(r"[\u0600-\u06FF]", explanation.answer_text):
        return explanation
    if "دستیاب نہیں" in explanation.answer_text:
        text = templates.not_available_text("ur", roman=True)
    else:
        text = templates.unmatched_text("ur", roman=True)
    return explanation.model_copy(update={"answer_text": text})


def _answer_question(
    db: Session,
    company_id: str,
    question: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
    peer_company_ids: list[str] | None,
    tool_results: list[ToolResult] | None = None,
    scope_checked: bool = False,
    roman: bool = False,
) -> VerifiedExplanation:
    """Answer one classified question, script-matched to the question."""
    return _script_match(
        _answer_question_inner(
            db,
            company_id,
            question,
            classification,
            language,
            peer_company_ids,
            tool_results=tool_results,
            scope_checked=scope_checked,
            roman=roman,
        ),
        question,
        roman=roman,
    )


# --- Round 2 live wiring: planner+tools, conversation persistence,
# profit reconciliation, history retention/deletion (Phase 07-09). ---

_PROFIT_CHANGE_WORDS = (
    "why did profit",
    "why profit",
    "profit decline",
    "profit declined",
    "profit fell",
    "profit fall",
    "profit change",
    "profit changed",
    "profit drop",
    "profit dropped",
    "why did net income",
    "net income decline",
    "munafa kam",
    "munafa kyun",
    "profit kyun",
    "منافع کم",
    "منافع کیوں",
)


def _company_label(db: Session, company_id: str | None) -> str | None:
    """Ticker-or-name label for a stored company, or None."""
    if not company_id:
        return None
    try:
        company = get_company(db, company_id)
    except Exception:
        return None
    return company.external_ids.get("ticker") or company.name


def _load_conversation(
    db: Session, user: User, conversation_id: str | None
) -> AssistantConversationRow:
    """The caller's thread, or a fresh one; another user's id is 404."""
    if conversation_id is not None:
        row = repository.get_conversation(db, user.id, conversation_id)
        if row is None:
            raise AssistantDomainError("not_found", 404)
        return row
    row = AssistantConversationRow(
        id=str(uuid4()),
        user_id=user.id,
        company_id=None,
        company_label=None,
        peer_company_ids=[],
        period_year=None,
        topic=None,
        focal_concepts=[],
        language_kind="en",
        expertise="general",
    )
    return repository.save_conversation(db, row)


def _run_plan_tools(
    db: Session,
    user: User,
    plan: QueryPlan,
    *,
    company_id: str | None,
    peer_company_ids: list[str],
    question: str,
) -> list[ToolResult]:
    """Execute the planner's allowlisted tools for this ask (P09-018).

    Every call is permission-checked by the executor for this caller;
    news/macro stay not-available (no licensed source) and personal
    research is owner-only. Results gate the answer paths below —
    e.g. a knowledge hit answers a definition the catalogue cannot,
    and a denied/not-available tool is never dressed as data.
    """
    executor = build_tool_executor(db, user)
    context = ToolContext(
        user_id=user.id, authenticated=True, licensed_source=False, owner_id=user.id
    )
    tool_input = ToolInput(
        company_id=company_id,
        peer_company_ids=peer_company_ids[:20],
        metric_ids=list(plan.metric_ids)[:30],
        period_year=plan.period_year,
        question=question,
    )
    return executor.call_many([(tool, tool_input) for tool in plan.tools], context)


def _knowledge_answer(
    results: list[ToolResult], language: AssistantLanguage, *, roman: bool = False
) -> VerifiedExplanation | None:
    """Answer from a planned education/product-help tool hit, if any.

    The claim text is the bounded retrieved entry, bound to Evidence
    carrying its collection, licence label and internal-use marking.
    """
    for result in results:
        if result.tool not in ("education", "product_help") or result.status != "ok":
            continue
        entries = result.data.get("entries")
        if not isinstance(entries, list) or not entries:
            continue
        first = entries[0]
        if not isinstance(first, dict):
            continue
        claim_key = "claim_roman" if roman else f"claim_{language}"
        claim = str(first.get(claim_key) or first.get("claim", "")).strip()
        if not claim:
            continue
        evidence = Evidence(
            source=f"Knowledge collection: {first.get('collection', '')}",
            filing_or_field=f"{first.get('id', '')} / {first.get('section', '')}",
            formula="repo-owned knowledge entry",
            inputs={
                "collection": str(first.get("collection", "")),
                "version": str(first.get("version", "")),
                "license_status": str(first.get("licence_status", "")),
                "licence_label": str(first.get("licence_label", "")),
                "internal_use_only": str(first.get("internal_use_only", "")),
                "retrieval_method": str(first.get("retrieval_method", "")),
            },
            timestamp=datetime.now(UTC),
            version=str(first.get("version", "")) or "1.0.0",
            result=str(first.get("title", "")),
            output_label="system_calculated",
        )
        return VerifiedExplanation(
            answer_text=claim,
            mode="deterministic_fallback",
            language=language,
            claims=[
                ClaimCheckResult(
                    claim_text=claim,
                    supported=True,
                    supporting_evidence_index=0,
                    reason=f"bound to knowledge entry {first.get('id', '')}",
                )
            ],
            cited_evidence=[evidence],
            generated_at=datetime.now(UTC),
        )
    return None


def _is_profit_change_question(question: str) -> bool:
    # Whole-phrase matching: a substring check reads "منافع کمپنی"
    # (profit ... company) as "منافع کم" (profit fell) and would
    # substitute a profit-change walk for a retained-earnings line.
    lowered = question.lower()
    return any(
        re.search(r"(?<!\w)" + re.escape(word).replace(r"\ ", r"[\s\-]+") + r"(?!\w)", lowered)
        for word in _PROFIT_CHANGE_WORDS
    )


def _answer_profit_reconciliation(
    db: Session,
    company_id: str,
    classification: QuestionClassification,
    language: AssistantLanguage,
    classification_question: str = "",
) -> VerifiedExplanation:
    """Live profit-decline reconciliation caller (P08-003..008).

    Reads the two most recent validated annual statements (the asked
    year and the one before it when a year is named), reconciles the
    net-income change into arithmetic contributions of the reported
    lines, and states the unexplained residual. Arithmetic only —
    no management attribution or causal claim is manufactured, and
    a missing reported line (e.g. operating expenses, which the
    canonical model does not carry) stays missing.
    """
    try:
        statements = list_valid_statements(db, company_id)
    except Exception:
        return _not_available(language, reason="validated statements are not available")
    annual = [row for row in statements if row.period_type == "annual"] or list(statements)
    by_period: dict[date, FinancialStatement] = {}
    for row in annual:
        existing = by_period.get(row.period_end)
        if existing is None or row.filed_at > existing.filed_at:
            by_period[row.period_end] = row
    periods = sorted(by_period)
    if classification.period_year is not None:
        periods = [day for day in periods if day.year <= classification.period_year]
    if len(periods) < 2:
        return _not_available(
            language, reason="two reported periods are needed to reconcile a profit change"
        )
    previous = by_period[periods[-2]]
    current = by_period[periods[-1]]
    keys = (
        "revenue",
        "cost_of_goods_sold",
        "operating_expenses",
        "interest_expense",
        "income_tax_expense",
        "net_income",
    )
    reconciliation = reconcile_profit_change(
        {key: previous.items.get(key) for key in keys},
        {key: current.items.get(key) for key in keys},
        currency=current.currency,
        period_label=f"{previous.period_end.isoformat()} to {current.period_end.isoformat()}",
    )
    if reconciliation.net_income_change is None:
        return _not_available(language, reason="net income is not reported for both periods")
    currency = current.currency
    change = reconciliation.net_income_change
    roman = standalone.detect_script(classification_question) == "roman"
    # False premise (P08-009): "why did profit fall" when the verified
    # change is a rise (or the reverse) is corrected politely first;
    # the walk itself then shows the arithmetic either way.
    lowered = classification_question.lower()
    claimed_fall = any(
        word in lowered
        for word in ("fall", "fell", "declin", "drop", "kam hua", "kam hui", "کم ہوا")
    )
    claimed_rise = any(
        word in lowered for word in ("rise", "rose", "grow", "grew", "barha", "بڑھا")
    )
    premise_false = (claimed_fall and change > 0) or (claimed_rise and change < 0)
    if language == "ur":
        intro = (
            f"خالص منافع {previous.period_end.year} سے {current.period_end.year} تک "
            f"{format_plain_number(change)} {currency} تبدیل ہوا۔ "
            "یہ حسابی حصہ داری ہے، سبب کا دعویٰ نہیں:"
        )
        note = "جہاں رپورٹ شدہ سطر موجود نہیں، وہاں حصہ بیان نہیں کیا گیا۔"
    else:
        intro = (
            f"Net income changed by {format_plain_number(change)} {currency}, "
            f"from {format_plain_number(reconciliation.previous_net_income or change)} "
            f"{currency} in {previous.period_end.year} to "
            f"{format_plain_number(reconciliation.current_net_income or change)} "
            f"{currency} "
            f"in {current.period_end.year}. "
            "These are arithmetic contributions, not a claimed cause:"
        )
        note = (
            "Where a reported line is missing, its contribution is not stated "
            "and the rest stays in the unexplained residual."
        )
    lines = [intro, *reconciliation.summary_lines(), note]
    if premise_false:
        lines.insert(0, templates.premise_correction_text(language, roman=roman))
    lines.append(templates.uncertainty_text(language, roman=roman))
    evidence = Evidence(
        source=current.provider or "validated filing",
        filing_or_field=current.filing_reference,
        formula="profit reconciliation from reported lines",
        inputs={
            "previous_period_end": previous.period_end.isoformat(),
            "current_period_end": current.period_end.isoformat(),
            "previous_net_income": str(reconciliation.previous_net_income),
            "current_net_income": str(reconciliation.current_net_income),
            "explained_change": str(reconciliation.explained_change),
            "unexplained_residual": str(reconciliation.unexplained_residual),
            "currency": currency,
        },
        timestamp=datetime.now(UTC),
        version="1.0.0",
        result=str(change),
        output_label="system_calculated",
    )
    return VerifiedExplanation(
        answer_text="\n".join(lines),
        mode="deterministic_fallback",
        language=language,
        claims=[
            ClaimCheckResult(
                claim_text=line,
                supported=True,
                supporting_evidence_index=0,
                reason="arithmetic contribution from reported lines",
            )
            for line in lines
        ],
        cited_evidence=[evidence],
        generated_at=datetime.now(UTC),
    )


@dataclass(frozen=True)
class _TurnContext:
    """Resolved live-ask context after planner + conversation turn."""

    conversation: AssistantConversationRow
    action: str
    plan: QueryPlan
    company_id: str | None
    peer_company_ids: list[str]
    classification: QuestionClassification
    tool_results: list[ToolResult]
    named_unstored: str | None = None
    carried_concepts: tuple[str, ...] = ()


def _resolve_turn(
    db: Session,
    user: User,
    question: str,
    *,
    conversation_id: str | None,
    request_company_id: str | None,
    request_peer_ids: list[str] | None,
) -> _TurnContext:
    """Planner + conversation turn + tools, resolved to stored ids.

    Entities named in the question win over selected/carried context
    (switch/compare/correction); clear drops the company; a follow-up
    date or correction moves the carried period; a topic change keeps
    the company. The resolved context is persisted before answering,
    so the next ask in the thread continues from it.
    """
    conversation = _load_conversation(db, user, conversation_id)
    carried_company_id = conversation.company_id
    carried_label = conversation.company_label
    ui_switched = (
        request_company_id is not None
        and carried_company_id is not None
        and request_company_id != carried_company_id
    )
    if request_company_id is not None and request_company_id != carried_company_id:
        # The UI selection changed: it becomes the carried company
        # unless the question itself names another one.
        carried_company_id = request_company_id
        carried_label = _company_label(db, request_company_id)
    # A company switch drops the old company's referent and peer
    # cohort unless the question explicitly carries it over ("same
    # question for this company") or names a new concept itself.
    # A stale focal metric must never answer for the new company.
    focal_concepts = tuple(conversation.focal_concepts or [])
    if ui_switched:
        named = tuple(c for c in classify_question(question).concept_ids if c != "cash")
        lowered_q = question.lower()
        referent = bool(re.search(r"\b(?:same|it|that|this|yehi|wohi)\b", lowered_q)) or any(
            word in question for word in ("یہی", "اسی", "وہی")
        )
        if not named and not referent:
            focal_concepts = ()
    carried_period = conversation.period_year
    if carried_period is None and carried_company_id is not None:
        try:
            annual_years = [
                row.period_end.year
                for row in list_valid_statements(db, carried_company_id)
                if row.period_type == "annual"
            ]
            if annual_years:
                carried_period = max(annual_years)
        except Exception:
            pass
    state = ConversationState(
        owner_id=user.id,
        thread_id=conversation.id,
        company_ticker=carried_label,
        peer_tickers=tuple(conversation.peer_company_ids),
        period_year=carried_period,
        topic=conversation.topic,
        language_kind=conversation.language_kind,
        expertise=conversation.expertise,
        focal_concepts=focal_concepts,
    )
    outcome = apply_turn(state, question)
    plan = outcome.plan
    action = outcome.action
    company_id: str | None = carried_company_id
    label: str | None = carried_label
    peer_ids: list[str] = list(
        request_peer_ids
        if request_peer_ids is not None
        else ([] if ui_switched else conversation.peer_company_ids)
    )
    named_unstored: str | None = None
    if action == "clear":
        company_id = None
        label = None
        peer_ids = []
    elif plan.entities:
        resolved = [find_company_by_ticker(db, entity.ticker) for entity in plan.entities]
        first = resolved[0]
        if first is None:
            named_unstored = plan.entities[0].name
            company_id = None
            label = plan.entities[0].ticker
            peer_ids = []
        else:
            company_id = first.company_id
            label = plan.entities[0].ticker
            peer_ids = [
                company.company_id
                for company in resolved[1:]
                if company is not None and company.company_id != company_id
            ]
            if len(plan.entities) > 1 and len(peer_ids) < len(plan.entities) - 1:
                named_unstored = plan.entities[1].name
    classification = classify_question(question)
    period_year = classification.period_year or outcome.state.period_year
    if classification.period_type == "quarterly" and classification.period_year is None:
        # "Latest quarter" means the newest quarter there is; the
        # carried annual year must not filter it away.
        period_year = None
    if classification.period_month is not None and classification.period_year is None:
        # An explicit period-end month with no year ("June
        # quarter") selects the latest such period end; the
        # carried annual year must not filter it away.
        period_year = None
    if _is_profit_change_question(question) and classification.period_year is None:
        # "Why did profit fall last year?" asks about the latest
        # change, not a move to the previous period: the walk needs
        # the two most recent periods (P08-005).
        period_year = None
        if action == "followup_date":
            action = "ask"
    if period_year != classification.period_year:
        classification = _replace(classification, period_year=period_year)
    # Persist the carried context (never claim text).
    conversation.company_id = company_id
    conversation.company_label = label
    conversation.peer_company_ids = peer_ids
    conversation.period_year = outcome.state.period_year or period_year
    if company_id is not None and conversation.period_year is None:
        # Seed the carried period from the latest validated annual
        # statement so a bare "last year" follow-up has a year to move
        # from. Failure leaves it unset, never guessed.
        try:
            annual_years = [
                row.period_end.year
                for row in list_valid_statements(db, company_id)
                if row.period_type == "annual"
            ]
            if annual_years:
                conversation.period_year = max(annual_years)
        except Exception:
            pass
    conversation.topic = outcome.state.topic
    conversation.focal_concepts = list(outcome.state.focal_concepts)
    conversation.language_kind = outcome.state.language_kind
    conversation.expertise = outcome.state.expertise
    conversation = repository.save_conversation(db, conversation)
    tool_results = _run_plan_tools(
        db, user, plan, company_id=company_id, peer_company_ids=peer_ids, question=question
    )
    return _TurnContext(
        conversation=conversation,
        action=action,
        plan=plan,
        company_id=company_id,
        peer_company_ids=peer_ids,
        classification=classification,
        tool_results=tool_results,
        named_unstored=named_unstored,
        carried_concepts=outcome.state.focal_concepts,
    )


def _conversation_context(turn: _TurnContext, language: AssistantLanguage) -> ConversationContext:
    """The persisted context + follow-ups returned with the answer."""
    state = ConversationState(
        owner_id=turn.conversation.user_id,
        thread_id=turn.conversation.id,
        company_ticker=turn.conversation.company_label if turn.company_id else None,
        peer_tickers=tuple(turn.peer_company_ids),
        period_year=turn.conversation.period_year,
        topic=turn.conversation.topic,
        language_kind=turn.conversation.language_kind,
        expertise=turn.conversation.expertise,
    )
    follow_ups = list(follow_up_suggestions(state, language))
    return ConversationContext(
        conversation_id=turn.conversation.id,
        action=turn.action,
        company_id=turn.company_id,
        company_label=turn.conversation.company_label if turn.company_id else None,
        peer_company_ids=list(turn.peer_company_ids),
        period_year=turn.conversation.period_year,
        topic=turn.conversation.topic,
        language_kind=turn.conversation.language_kind,
        expertise=turn.conversation.expertise,
        follow_ups=follow_ups,
        plan_intent=turn.plan.intent,
        tools_used=[result.tool for result in turn.tool_results],
    )


def _save_answer(
    db: Session,
    user: User,
    turn: _TurnContext,
    *,
    question: str,
    language: AssistantLanguage,
    explanation: VerifiedExplanation,
    input_method: InputMethod,
    speak_answer: bool,
) -> AssistantAnswer:
    """Save the answer to history in its thread and build the response."""
    # Privacy-safe fallback accounting: reason codes only, never the
    # question or answer text (section 4 audit).
    try:
        provider_configured = has_llm_provider()
    except Exception:
        provider_configured = False
    logger.info(
        "assistant_answer mode=%s intent=%s kind=%s provider_configured=%s",
        explanation.mode,
        turn.plan.intent,
        turn.plan.answer_intent,
        provider_configured,
    )
    entry = new_history_entry(
        user_id=user.id,
        company_id=turn.company_id,
        question=question,
        input_method=input_method,
        language=language,
        answer=explanation,
        conversation_id=turn.conversation.id,
    )
    repository.save_entry(db, entry)
    context = _conversation_context(turn, language)
    return AssistantAnswer(
        answer=explanation,
        history_id=entry.id,
        input_method=input_method,
        speak_text=explanation.answer_text if speak_answer else None,
        conversation=context,
        follow_ups=list(context.follow_ups),
    )


_BARE_PERIOD_WORDS = frozenset(
    {
        "what",
        "about",
        "and",
        "for",
        "in",
        "the",
        "a",
        "an",
        "of",
        "last",
        "previous",
        "prior",
        "next",
        "following",
        "year",
        "quarter",
        "quarterly",
        "annual",
        "annually",
        "instead",
        "now",
        "then",
        "please",
        "show",
        "me",
        "it",
        "that",
        "this",
        "january",
        "february",
        "march",
        "april",
        "may",
        "june",
        "july",
        "august",
        "september",
        "october",
        "november",
        "december",
        "pichla",
        "pichlay",
        "agla",
        "saal",
        "mein",
        "aur",
        "kya",
        "hai",
        "tha",
        "thi",
        "seh",
        "mahi",
    }
)


def _is_bare_period_followup(question: str) -> bool:
    """True when the question only moves the period ("what about last year?").

    A substantive question that merely mentions a period ("carbon
    emissions last year") is not a bare follow-up and must never be
    answered with a generic summary dump.
    """
    words = re.findall(r"[a-z']+", question.lower())
    if not words:
        return False
    return all(word in _BARE_PERIOD_WORDS or word.isdigit() for word in words)


def _is_referent_followup(question: str) -> bool:
    """True when the question points back at the carried concept.

    "What is it for the quarter ending December 2024?", "What is it
    for this company?", Urdu/Roman equivalents, or a bare period
    move. A new substantive topic is not a referent follow-up.
    """
    lowered = question.lower()
    if any(
        word in lowered for word in ("source", "filing", "evidence", "saboot", "ماخذ", "فائلنگ")
    ):
        return False
    if _is_bare_period_followup(question):
        return True
    if re.search(r"\b(?:it|that|this)\b", lowered) and re.search(
        r"\b(?:for|in|quarter|year|company|now)\b", lowered
    ):
        return True
    if any(
        phrase in question
        for phrase in (
            "اس کمپنی",
            "اسی کمپنی",
            "اسی کے لیے",
            "اس کے لیے",
            "اب اسی",
            "یہ کتنا",
            "یہ کتنی",
            "اس کا",
            "اس کی",
            "یہی بتائیں",
            "اب بتائیں",
            "اب دکھائیں",
        )
    ):
        return True
    if re.search(r"\b(?:yeh|ye|woh|wohi)\b.*\b(?:kitna|kitni|company)\b", lowered):
        return True
    if any(
        phrase in lowered
        for phrase in (
            "is company ke liye",
            "isi company ke liye",
            "ab is ke liye",
            "yehi batao",
            "is ka kitna",
            "is ki kitni",
            "ab batao",
            "ab dikhao",
            "aur batao",
            "phir batao",
        )
    ):
        # A bare tell/show follow-up only points back when it names
        # no new topic of its own.
        return detect_topic(question) is None
    return False


def _sibling_concept(question: str, carried: tuple[str, ...]) -> str | None:
    """The sibling concept a short qualifier follow-up asks for.

    "What about the operating one?" after a margin keeps the margin
    family and swaps the qualifier; after a profit line it swaps the
    profit line; after a cash-flow figure it swaps that flow. The
    carried family decides, in English, Urdu script or Roman Urdu.
    A substantive new question is not a sibling follow-up.
    """
    if not carried:
        return None
    lowered = question.lower()
    words = re.findall(r"[a-z']+|[\u0600-\u06ff]+", lowered)
    if len(words) > 9:
        return None
    if not any(
        word in lowered
        for word in (
            "one",
            "wala",
            "wali",
            "about",
            "aur",
            "والا",
            "والی",
            "اب",
            "what",
            "and",
            "after",
            "share",
            "before",
            "baad",
            "بعد",
            "پہلے",
        )
    ):
        return None
    qualifier: str | None = None
    for name, cues in (
        # Cost-scope qualifiers swap the margin family member:
        # after all costs is net, before interest/tax is
        # operating, direct costs only is gross.
        (
            "net",
            (
                "after all costs",
                "after all expenses",
                "تمام اخراجات کے بعد",
                "tamam kharchon ke baad",
            ),
        ),
        (
            "operating",
            (
                "before interest and tax",
                "before interest",
                "سود اور ٹیکس سے پہلے",
                "sood aur tax se pehle",
            ),
        ),
        ("gross", ("direct costs", "direct cost", "gross", "majmooi", "مجموعی")),
        ("operating", ("operating", "amli", "عملی", "آپریٹنگ")),
        ("net", ("net", "khalis", "خالص")),
        ("free", ("free", "aazad", "آزاد")),
        ("equity", ("equity", "owners", "malikan", "مالکان", "حصص دار")),
        ("assets", ("assets", "asason", "اثاثوں", "اثاثے")),
        ("invested", ("invested capital", "sarmaya", "سرمایہ کاری")),
    ):
        if any(cue in lowered for cue in cues):
            qualifier = name
            break
    if qualifier is None:
        return None
    family = carried[0]
    margins = {"MET-003", "MET-004", "MET-005", "MET-016"}
    returns = {"MET-006", "MET-007", "MET-008"}
    cash_flows = {"MET-014", "MET-015", "MET-016", "operating_cash_flow"}
    profit_lines = {"net_income", "operating_income", "gross_profit"}
    if family in margins:
        return {
            "gross": "MET-003",
            "operating": "MET-004",
            "net": "MET-005",
            "free": "MET-016",
        }.get(qualifier)
    if family in returns:
        return {"equity": "MET-006", "assets": "MET-007", "invested": "MET-008"}.get(qualifier)
    if family in cash_flows:
        return {"operating": "MET-014", "free": "MET-015"}.get(qualifier)
    if family in profit_lines:
        return {
            "gross": "gross_profit",
            "operating": "operating_income",
            "net": "net_income",
        }.get(qualifier)
    return None


def _is_after_capex_followup(question: str) -> bool:
    """True for a bare "after capex?" style follow-up.

    In an operating-cash-flow thread that asks for the cash left
    after capital spending (free cash flow), never the capex
    amount itself. A question asking how much was spent is the
    capex line and is not this follow-up.
    """
    lowered = question.lower()
    if len(lowered.split()) > 7 or any(char.isdigit() for char in lowered):
        return False
    if any(word in lowered for word in ("spent", "kharcha kitna")) or re.search(
        r"\bspend\b", lowered
    ):
        return False
    after = any(
        word in lowered
        for word in ("after", "baad", "بعد", "minus", "less", "subtract", "ghata", "منہا")
    )
    capex = any(
        word in lowered
        for word in (
            "capex",
            "capital expenditure",
            "capital spending",
            "equipment",
            "machinery",
            "machine",
            "machines",
            "machinein",
            "mashin",
            "مشینری",
            "مشین",
            "مشینیں",
            "آلات",
            "سرمایہ جاتی",
            "saz o saman",
            "plant",
        )
    )
    return after and capex


def _is_source_followup(question: str, classification: QuestionClassification) -> bool:
    """True when the question asks for the carried figure's source."""
    if classification.answer_kind == "reference_followup":
        return True
    if concepts.is_source_of_value(question):
        return True
    lowered = question.lower()
    return any(
        word in lowered for word in ("source", "filing", "reference", "ماخذ", "حوالہ")
    ) and any(word in lowered for word in ("it", "that", "this", "support", "اس", "یہ"))


def _answer_turn(
    db: Session,
    user: User,
    turn: _TurnContext,
    question: str,
    language: AssistantLanguage,
    *,
    roman: bool = False,
    scope_checked: bool = False,
) -> VerifiedExplanation:
    """Answer one resolved turn: clear/clarify/named/company/standalone."""
    if turn.action == "clear":
        return VerifiedExplanation(
            answer_text=templates.standalone_text(language, "standalone_cleared", roman=roman),
            mode="deterministic_fallback",
            language=language,
            claims=[],
            cited_evidence=[],
            generated_at=datetime.now(UTC),
        )
    # After-capex follow-up in a cash-flow thread: the cash left
    # after capital spending is free cash flow, never the capex
    # amount. Without that carried context the bare question
    # clarifies below instead of substituting capex.
    if (
        turn.company_id is not None
        and _is_after_capex_followup(question)
        and any(
            concept in turn.carried_concepts
            for concept in ("MET-014", "operating_cash_flow", "MET-015", "MET-016")
        )
    ):
        turn.conversation.focal_concepts = ["MET-015"]
        turn.conversation.topic = "metric"
        repository.save_conversation(db, turn.conversation)
        followup = _replace(
            turn.classification,
            intent="metric",
            answer_kind="value",
            metric_ids=("MET-015",),
            line_item_keys=(),
            concept_ids=("MET-015",),
        )
        return _answer_question(
            db,
            turn.company_id,
            question,
            followup,
            language,
            turn.peer_company_ids or None,
            tool_results=turn.tool_results,
            scope_checked=scope_checked,
            roman=roman,
        )
    if turn.classification.answer_kind == "clarification":
        return VerifiedExplanation(
            answer_text=templates.standalone_text(language, "derived_clarification", roman=roman),
            mode="deterministic_fallback",
            language=language,
            claims=[],
            cited_evidence=[],
            generated_at=datetime.now(UTC),
        )
    sibling = _sibling_concept(question, turn.carried_concepts)
    if sibling is not None and sibling not in turn.carried_concepts:
        if turn.company_id is None:
            return standalone.definition_for_concept(sibling, language, roman=roman)
        # The sibling becomes the carried topic for the next turn.
        turn.conversation.focal_concepts = [sibling]
        turn.conversation.topic = "metric" if sibling.startswith("MET-") else "line_item"
        repository.save_conversation(db, turn.conversation)
        followup = _replace(
            turn.classification,
            intent="metric" if sibling.startswith("MET-") else "line_item",
            answer_kind="value",
            metric_ids=(sibling,) if sibling.startswith("MET-") else (),
            line_item_keys=() if sibling.startswith("MET-") else (sibling,),
            concept_ids=(sibling,),
        )
        return _answer_question(
            db,
            turn.company_id,
            question,
            followup,
            language,
            turn.peer_company_ids or None,
            tool_results=turn.tool_results,
            scope_checked=scope_checked,
            roman=roman,
        )
    # Scope and definition questions never need a stored company
    # (slice-3 black-box QA): an advice/prediction question naming an
    # unstored or ambiguous company must still be declined, and a
    # "what does X mean / how is X calculated" question must still be
    # explained, instead of hitting the named-company gate below.
    # A language follow-up after a *value* answer re-states that
    # value in the requested language; it must not drop the figure
    # and fall back to a definition. After a definition it stays a
    # definition (the educational path below).
    if (
        turn.classification.answer_kind == "language_followup"
        and turn.company_id is not None
        and turn.conversation.topic in ("metric", "line_item")
        and turn.carried_concepts
    ):
        carried = turn.carried_concepts
        metric_ids = tuple(c for c in carried if c.startswith("MET-"))
        line_keys = tuple(c for c in carried if not c.startswith("MET-"))
        followup = _replace(
            turn.classification,
            intent="metric" if metric_ids else "line_item",
            answer_kind="value",
            metric_ids=metric_ids,
            line_item_keys=line_keys,
            concept_ids=carried,
        )
        return _answer_question(
            db,
            turn.company_id,
            question,
            followup,
            language,
            turn.peer_company_ids or None,
            tool_results=turn.tool_results,
            scope_checked=scope_checked,
            roman=roman,
        )
    # Referent follow-up: "What is it for the quarter ending
    # December 2024?" after a value answer, or "What is it for this
    # company?" after a definition, asks the carried concept's value
    # for the new period/company. The carried focal concepts are the
    # referent; a new substantive topic never takes this branch.
    if (
        turn.company_id is not None
        and turn.carried_concepts
        and turn.classification.intent == "unmatched"
        and _is_referent_followup(question)
        and query_guard.classify_non_stock_query(question) is None
    ):
        carried = turn.carried_concepts
        metric_ids = tuple(
            dict.fromkeys(
                "MET-014" if concept == "operating_cash_flow" else concept
                for concept in carried
                if concept.startswith("MET-") or concept == "operating_cash_flow"
            )
        )
        line_keys = tuple(
            concept
            for concept in carried
            if not concept.startswith("MET-") and concept != "operating_cash_flow"
        )
        if metric_ids or line_keys:
            followup = _replace(
                turn.classification,
                intent="metric" if metric_ids else "line_item",
                answer_kind="value",
                metric_ids=metric_ids,
                line_item_keys=line_keys,
                concept_ids=carried,
            )
            return _answer_question(
                db,
                turn.company_id,
                question,
                followup,
                language,
                turn.peer_company_ids or None,
                tool_results=turn.tool_results,
                scope_checked=scope_checked,
            )
    # Peer follow-up: "How does that compare with peers?" compares
    # the carried figure, labelled with its median/range — never
    # every metric at once and never bare decimals.
    if (
        turn.company_id is not None
        and turn.classification.intent == "comparison"
        and not turn.classification.metric_ids
        and any(c.startswith("MET-") for c in turn.carried_concepts)
    ):
        carried_metrics = tuple(c for c in turn.carried_concepts if c.startswith("MET-"))
        followup = _replace(
            turn.classification, metric_ids=carried_metrics, concept_ids=carried_metrics
        )
        return _answer_question(
            db,
            turn.company_id,
            question,
            followup,
            language,
            turn.peer_company_ids or None,
            tool_results=turn.tool_results,
            scope_checked=scope_checked,
            roman=roman,
        )
    # Spread/range/median asked with a peer cohort supplied in the
    # request is that cohort's comparison for the anchored metric
    # ("spread lowest to highest for final margin"), never an
    # own-company dump. Without supplied peers or an explicit
    # peer trigger, a spread question stays own-company.
    if (
        turn.company_id is not None
        and turn.peer_company_ids
        and turn.classification.intent in ("metric", "definition", "unmatched")
        and any(
            word in question.lower()
            for word in (
                "spread",
                "range",
                "median",
                "lowest to highest",
                "highest to lowest",
                "above or below",
                "وسط",
                "darmiyan",
            )
        )
    ):
        anchor = turn.classification.metric_ids or concepts.peer_anchor_metric_ids(question)
        if not anchor:
            anchor = tuple(c for c in turn.carried_concepts if c.startswith("MET-"))
        if anchor:
            followup = _replace(
                turn.classification,
                intent="comparison",
                answer_kind="peer_comparison",
                metric_ids=anchor,
                line_item_keys=(),
                concept_ids=anchor,
            )
            return _answer_question(
                db,
                turn.company_id,
                question,
                followup,
                language,
                turn.peer_company_ids or None,
                tool_results=turn.tool_results,
                scope_checked=scope_checked,
                roman=roman,
            )
    # Bare "what is <metric>?" with a company selected asks that
    # company's figure (free cash flow included), not a definition
    # alone. An explicit meaning/formula question stays a definition.
    if (
        turn.company_id is not None
        and turn.classification.intent == "definition"
        and turn.classification.metric_ids
        and not any(
            word in question.lower()
            for word in (
                "meaning",
                "mean",
                "meant",
                "define",
                "definition",
                "formula",
                "calculated",
                "calculate",
                "matlab",
                "samjhao",
                "samjha do",
                "کیا مطلب",
                "مطلب کیا",
                "فارمولا",
            )
        )
    ):
        followup = _replace(turn.classification, intent="metric", answer_kind="value")
        return _answer_question(
            db,
            turn.company_id,
            question,
            followup,
            language,
            turn.peer_company_ids or None,
            tool_results=turn.tool_results,
            scope_checked=scope_checked,
            roman=roman,
        )
    # Source follow-up: after a *value* answer it names that
    # figure's actual filing locator; after a *definition* the
    # educational path below names the verified reference for the
    # carried formula. Neither is a generic evidence description.
    if (
        turn.company_id is not None
        and turn.carried_concepts
        and turn.conversation.topic in ("metric", "line_item")
        and _is_source_followup(question, turn.classification)
        and turn.classification.answer_kind != "source_of_value"
    ):
        carried = turn.carried_concepts
        metric_ids = tuple(
            dict.fromkeys(
                "MET-014" if concept == "operating_cash_flow" else concept
                for concept in carried
                if concept.startswith("MET-") or concept == "operating_cash_flow"
            )
        )
        line_keys = tuple(
            concept
            for concept in carried
            if not concept.startswith("MET-") and concept != "operating_cash_flow"
        )
        if metric_ids or line_keys:
            followup = _replace(
                turn.classification,
                intent="metric" if metric_ids else "line_item",
                answer_kind="source_of_value",
                metric_ids=metric_ids,
                line_item_keys=line_keys,
                concept_ids=carried,
            )
            return _answer_question(
                db,
                turn.company_id,
                question,
                followup,
                language,
                turn.peer_company_ids or None,
                tool_results=turn.tool_results,
                scope_checked=scope_checked,
                roman=roman,
            )
    if query_guard.classify_non_stock_query(question) is None and (
        scope_checked or check_question_scope(question) is None
    ):
        educational = standalone.answer_educational_question(
            question,
            language,
            roman=roman,
            carried_concepts=turn.carried_concepts,
            company_selected=turn.company_id is not None,
        )
        if educational is not None:
            return educational
    if turn.company_id is None and (
        check_question_scope(question) is not None or turn.classification.intent == "definition"
    ):
        return standalone.answer_standalone_question(
            question, language, roman=roman, carried_concepts=turn.carried_concepts
        )
    # Altman applicability (QA-S3-07): with no stored/selected company,
    # state the Financials exclusion + insufficient verified inputs
    # instead of a bare clarification / not-stored line. No sector is
    # guessed for the named company and no score is stated.
    if (
        turn.company_id is None
        and "MET-025" in turn.classification.metric_ids
        and turn.classification.intent != "definition"
    ):
        return VerifiedExplanation(
            answer_text=templates.standalone_text(
                language, "standalone_altman_applicability", roman=roman
            ),
            mode="deterministic_fallback",
            language=language,
            claims=[],
            cited_evidence=[],
            generated_at=datetime.now(UTC),
        )
    if turn.plan.needs_clarification:
        return VerifiedExplanation(
            answer_text=templates.standalone_text(
                language, "standalone_clarification", roman=roman
            ),
            mode="deterministic_fallback",
            language=language,
            claims=[],
            cited_evidence=[],
            generated_at=datetime.now(UTC),
        )
    if turn.company_id is None and turn.named_unstored:
        return _not_available(
            language,
            reason=f"{turn.named_unstored} is not stored in this system yet",
        )
    if turn.action == "compare" and turn.named_unstored and not turn.peer_company_ids:
        return _not_available(
            language,
            reason=f"{turn.named_unstored} is not stored in this system yet",
        )
    if turn.company_id is not None:
        classification = turn.classification
        if turn.action == "compare" and classification.intent != "comparison":
            classification = _replace(classification, intent="comparison")
        elif (
            classification.intent == "unmatched"
            and not _is_profit_change_question(question)
            and (
                turn.action in ("switch", "correction")
                or (turn.action == "followup_date" and _is_bare_period_followup(question))
            )
        ):
            # A bare company switch/correction or a bare period move
            # summarises the new context. A substantive unmatched
            # question that merely mentions a period ("carbon
            # emissions last year") falls through to the honest
            # unmatched answer, never a summary dump.
            classification = _replace(classification, intent="summary")
        return _answer_question(
            db,
            turn.company_id,
            question,
            classification,
            language,
            turn.peer_company_ids or None,
            tool_results=turn.tool_results,
            scope_checked=scope_checked,
            roman=roman,
        )
    return standalone.answer_standalone_question(
        question, language, roman=roman, carried_concepts=turn.carried_concepts
    )


def _followup_language(
    question: str, language: AssistantLanguage, roman: bool
) -> tuple[AssistantLanguage, bool]:
    """Explicitly requested answer language/script for a follow-up.

    "Explain it in Urdu" is written in English but asks for Urdu
    script; Roman Urdu is a separate request. The requested form wins
    over the question's own script for this turn.
    """
    if classify_question(question).answer_kind != "language_followup":
        return language, roman
    requested = concepts.requested_language(question)
    if requested == "ur":
        return "ur", False
    if requested == "roman":
        return "ur", True
    if requested == "en":
        return "en", False
    return language, roman


def _guarded(question: str) -> bool:
    """True when the non-stock or scope guard will decline/redirect.

    Guarded questions never validate or persist a requested company:
    an advice question about an unknown company still gets the plain
    decline, exactly as before conversation persistence.
    """
    return query_guard.classify_non_stock_query(question) is not None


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
    conversation_id: str | None = None,
) -> AssistantAnswer:
    """Ask one question in a persisted conversation (FR-12, P09-011..018).

    The planner plans, allowlisted tools run for this caller, and the
    conversation turn (switch/clear/compare/follow-up/correction/
    topic) resolves the effective company before answering — a company
    named in the question wins over the selected one. The answer and
    its thread context are saved; if the history save fails the ask
    fails — an answer is never returned without its saved record.
    """
    clean_question = question.strip()
    if language is not None:
        resolved_language = _resolve_language(language, user)
    else:
        # Same script rule as the standalone ask: Urdu script and
        # Roman Urdu questions answer in Urdu (stored "ur") unless
        # the caller chose a language explicitly (P09-039).
        script = standalone.detect_script(clean_question)
        resolved_language = "ur" if script in ("ur", "roman") else _resolve_language(None, user)
    if not clean_question:
        raise AssistantDomainError("validation_error", 422)
    if peer_company_ids is not None and company_id in peer_company_ids:
        raise AssistantDomainError("validation_error", 422)
    if peer_company_ids is not None and len(set(peer_company_ids)) != len(peer_company_ids):
        raise AssistantDomainError("validation_error", 422)
    declined = check_question_scope(clean_question)
    guarded = declined is not None or _guarded(clean_question)
    company_stored = True
    try:
        get_company(db, company_id)
    except ValidationDomainError as exc:
        if not guarded:
            raise AssistantDomainError(exc.code, exc.status_code) from exc
        company_stored = False
    turn = _resolve_turn(
        db,
        user,
        clean_question,
        conversation_id=conversation_id,
        request_company_id=company_id if company_stored else None,
        request_peer_ids=peer_company_ids,
    )
    if declined is not None:
        explanation = _localize(
            declined,
            resolved_language,
            roman=standalone.detect_script(clean_question) == "roman" and language is None,
        )
        return _save_answer(
            db,
            user,
            turn,
            question=clean_question,
            language=resolved_language,
            explanation=explanation,
            input_method=input_method,
            speak_answer=speak_answer,
        )
    if guarded and turn.company_id is None:
        # Decline/redirect in the selected company's context without
        # persisting an unvalidated company id.
        explanation = _answer_question(
            db,
            company_id,
            clean_question,
            turn.classification,
            resolved_language,
            peer_company_ids,
            tool_results=turn.tool_results,
        )
        entry = new_history_entry(
            user_id=user.id,
            company_id=None,
            question=clean_question,
            input_method=input_method,
            language=resolved_language,
            answer=explanation,
            conversation_id=turn.conversation.id,
        )
        repository.save_entry(db, entry)
        context = _conversation_context(turn, resolved_language)
        return AssistantAnswer(
            answer=explanation,
            history_id=entry.id,
            input_method=input_method,
            speak_text=explanation.answer_text if speak_answer else None,
            conversation=context,
            follow_ups=list(context.follow_ups),
        )
    roman = standalone.detect_script(clean_question) == "roman" and language is None
    resolved_language, roman = _followup_language(clean_question, resolved_language, roman)
    explanation = _answer_turn(
        db, user, turn, clean_question, resolved_language, roman=roman, scope_checked=True
    )
    return _save_answer(
        db,
        user,
        turn,
        question=clean_question,
        language=resolved_language,
        explanation=explanation,
        input_method=input_method,
        speak_answer=speak_answer,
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
    conversation_id: str | None = None,
) -> AssistantAnswer:
    """Ask one question with an optional company (FR-12, FR-19).

    With `company_id` this is exactly the company ask. Without one,
    the conversation turn still applies: naming a stored company
    switches the thread to it, "clear company" drops it, and a
    follow-up continues the carried context. With no company in
    context it answers educational, methodology, and product-help
    questions deterministically — no LLM, no company figure, and an
    honest not-available answer for a company-specific question.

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
            conversation_id=conversation_id,
        )
    if peer_company_ids and conversation_id is None:
        # Peers only mean something against a selected/carried company.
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
    turn = _resolve_turn(
        db,
        user,
        clean_question,
        conversation_id=conversation_id,
        request_company_id=None,
        request_peer_ids=peer_company_ids,
    )
    resolved_language, roman = _followup_language(clean_question, resolved_language, roman)
    explanation = _answer_turn(db, user, turn, clean_question, resolved_language, roman=roman)
    return _save_answer(
        db,
        user,
        turn,
        question=clean_question,
        language=resolved_language,
        explanation=explanation,
        input_method=input_method,
        speak_answer=speak_answer,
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
    conversation_id: str | None = None,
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
        conversation_id=conversation_id,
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
                        {
                            "id": hit.entry.id,
                            "title": hit.entry.title,
                            "claim": hit.claim,
                            "claim_en": bounded_claim(hit.entry, "en"),
                            "claim_ur": bounded_claim(hit.entry, "ur"),
                            "claim_roman": bounded_claim(hit.entry, "roman"),
                            "collection": hit.entry.collection,
                            "section": hit.entry.section,
                            "version": hit.entry.version,
                            "licence_status": hit.licence_status,
                            "licence_label": hit.licence_label,
                            "internal_use_only": "true" if hit.internal_use_only else "false",
                            "retrieval_method": hit.method_label,
                        }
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
    entries = repository.list_all_entries(db, user.id)
    return retention_decision(entries, owner_id=user.id, now=now or datetime.now(UTC))


def export_own_history(db: Session, user: User) -> list[dict[str, object]]:
    """Minimised export of the caller's own history only (P10-007)."""
    entries = repository.list_all_entries(db, user.id)
    return export_history(entries, owner_id=user.id)


def delete_history_entry(db: Session, user: User, entry_id: str) -> None:
    """Delete one of the caller's own history entries (P09-027).

    Another user's entry (or a missing id) is 404 — deletion never
    reveals or touches another account's history.
    """
    if repository.get_entry(db, user.id, entry_id) is None:
        raise AssistantDomainError("not_found", 404)
    repository.delete_entries(db, user.id, [entry_id])


def delete_history_entries(db: Session, user: User, entry_ids: list[str]) -> int:
    """Delete the caller's own entries among `entry_ids`; returns count.

    Ids belonging to another user are silently excluded by the
    owner-scoped policy and repository delete.
    """
    entries = repository.list_all_entries(db, user.id)
    deletable = deletable_entry_ids(entries, owner_id=user.id, requested_ids=entry_ids)
    return repository.delete_entries(db, user.id, list(deletable))


def run_history_retention(
    db: Session, user: User, *, now: datetime | None = None
) -> dict[str, object]:
    """Apply the retention policy to the caller's own history.

    Deletes only the owner's expired entries and reports the counts
    plus the provisional retention length, labelled as provisional.
    """
    decision = history_retention(db, user, now=now)
    deleted = repository.delete_entries(db, user.id, [entry.id for entry in decision.expired])
    return {
        "deleted": deleted,
        "kept": len(decision.keep),
        "retention_days": decision.retention_days,
        "provisional": decision.provisional,
    }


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
    "delete_history_entries",
    "delete_history_entry",
    "export_own_history",
    "get_history_entry",
    "history_retention",
    "list_history",
    "plan_assistant_query",
    "run_history_retention",
    "transcribe_audio",
]
