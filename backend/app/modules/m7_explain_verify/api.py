"""M7 explain-verify public Python facade. Other modules import only this file.

Provider selection: an explicit `adapter` argument wins (tests inject
the fake). Otherwise the default adapter is built from the configured
keys — Gemini free primary, Groq free backup, failover between them
(the optional `local` provider may be named primary/backup instead;
see config/llm.yaml). No provider available, or every provider
failing, means the deterministic fallback
answers; a fake draft is never presented as an LLM explanation.
"""

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace as _dataclass_replace
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session

from app.contracts.assistant import (
    AssistantLanguage,
    ClaimCheckResult,
    ExplanationStatement,
    LlmCallRecord,
    VerifiedExplanation,
)
from app.contracts.canonical import FinancialStatement
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.risk import RiskFinding
from app.core.config import load_domain_config
from app.core.plain_format import DisplayContext
from app.modules.m2_validation.api import (
    ValidationDomainError,
    get_company,
    list_valid_statements,
)
from app.modules.m4_risk.api import RiskDomainError, list_latest_findings
from app.modules.m6_evidence.api import ReportDomainError, build_report
from app.modules.m7_explain_verify.adapters.adapter_factory import (
    build_default_llm_adapter,
)
from app.modules.m7_explain_verify.adapters.llm_adapter import (
    EvidenceContext,
    LlmAdapter,
    LlmCallDetail,
    LlmDraft,
    LlmPrompt,
    LlmProviderError,
)
from app.modules.m7_explain_verify.adapters.local_llm_config import (
    parse_local_llm_settings,
)
from app.modules.m7_explain_verify.domain.call_log import log_llm_call
from app.modules.m7_explain_verify.domain.company_summary import (
    SummaryDraft,
    finding_sentence,
)
from app.modules.m7_explain_verify.domain.company_summary import (
    build_company_summary as _build_company_summary,
)
from app.modules.m7_explain_verify.domain.errors import ExplainDomainError
from app.modules.m7_explain_verify.domain.explanation import assemble_explanation
from app.modules.m7_explain_verify.domain.explanation_pipeline import (
    MAX_REGENERATIONS,
    Composer,
    PipelineResult,
    run_explanation_pipeline,
)
from app.modules.m7_explain_verify.domain.fallback import (
    fallback_for_evidence,
    fallback_for_finding,
    fallback_for_report,
)
from app.modules.m7_explain_verify.domain.fallback_metrics import (
    FallbackMetrics,
    FallbackSnapshot,
)
from app.modules.m7_explain_verify.domain.llm_quota import DailyLlmQuota
from app.modules.m7_explain_verify.domain.profit_reconciliation import (
    ProfitReconciliation,
    classify_attribution,
    reconcile_profit,
)
from app.modules.m7_explain_verify.domain.scope_guard import (
    DECLINE_TEXT,
    classify_question,
)
from app.modules.m7_explain_verify.domain.sentence_evidence import (
    BoundSentence,
    EvidenceFact,
    SentenceCheck,
    verify_bound_sentences,
)
from app.modules.m7_explain_verify.domain.verifier import verify_statements as _verify

logger = logging.getLogger(__name__)

# Process-local daily quota for real LLM generations (FR-24). Past the
# cap the deterministic fallback answers; see domain/llm_quota.py.
_llm_quota = DailyLlmQuota()
_fallback_metrics = FallbackMetrics()
_deterministic_only: ContextVar[bool] = ContextVar("deterministic_only", default=False)


@contextmanager
def deterministic_execution() -> Iterator[None]:
    """Force the M7 public execution boundary to use verified templates only.

    Intended for offline evaluation. Context-local state prevents concurrent
    requests and production provider selection from affecting each other.
    """
    token = _deterministic_only.set(True)
    try:
        yield
    finally:
        _deterministic_only.reset(token)


def local_llm_configured() -> bool:
    """True when the optional local LLM would actually be used (AUD-048j).

    For /health: config/providers.yaml must name ``local`` primary or
    backup and config/llm.yaml must enable it with a valid local
    section (model named, locality rules pass). Anything malformed
    fails closed to False, matching adapter construction. Boolean
    only — no URL or model name leaves the process.
    """
    try:
        providers = load_domain_config("providers.yaml")
        llm = providers.get("llm")
        if not isinstance(llm, dict) or "local" not in {
            llm.get("primary"),
            llm.get("backup"),
        }:
            return False
        local = parse_local_llm_settings(load_domain_config("llm.yaml"))
    except (FileNotFoundError, ValueError):
        return False
    return local is not None and local.enabled and bool(local.model)


def _declined_explanation() -> VerifiedExplanation:
    """The scope-declined answer (FR-13): decline and say what is possible."""
    return VerifiedExplanation(
        answer_text=DECLINE_TEXT,
        mode="scope_declined",
        claims=[],
        cited_evidence=[],
        generated_at=datetime.now(UTC),
    )


def _default_adapter() -> LlmAdapter | None:
    """The configured provider adapter, or None for honest fallback.

    A broken provider config must not break explanations (fault
    isolation, FR-24): log it and fall back to the deterministic text.
    """
    if _deterministic_only.get():
        return None
    try:
        return build_default_llm_adapter()
    except Exception:
        logger.exception("llm adapter configuration failed; using fallback")
        return None


def has_llm_provider() -> bool:
    """Return True when at least one configured LLM provider is ready."""
    return _default_adapter() is not None


def _log_attempts(
    adapter: LlmAdapter,
    prompt: LlmPrompt,
    draft: LlmDraft | None,
    response_ms: float,
    error_details: tuple[LlmCallDetail, ...] = (),
) -> None:
    """Write the NFR-9 log: one line per provider attempt when known.

    Attempt details travel immutably with the returned draft (or the
    raised provider error) — never in shared adapter state. Adapters
    without details (the test fake) log their single `describe_call`
    record, as before.
    """
    attempts = list(draft.details) if draft is not None else list(error_details)
    if attempts:
        for detail in attempts:
            log_llm_call(
                LlmCallRecord(
                    model_name=detail.model_name,
                    model_version=detail.model_version,
                    tokens_used=detail.tokens_used,
                    response_ms=detail.latency_ms,
                    estimated_cost=Decimal("0"),
                ),
                provider=detail.provider,
                input_tokens=detail.input_tokens,
                output_tokens=detail.output_tokens,
                shadow_cost_usd=detail.shadow_cost_usd,
                shadow_price_version=detail.shadow_price_version,
                error=detail.error,
            )
    elif draft is not None:
        log_llm_call(adapter.describe_call(prompt, draft, response_ms))


def _entity_name(issuer: str) -> str:
    """Display name for an issuer label, via the alias config when known.

    A ticker issuer (``AAPL``) resolves to its company name so the
    sentence entity check compares names with names; an opaque id or
    empty issuer stays empty (entity unjudged, never guessed).
    """
    if not issuer:
        return ""
    try:
        raw = load_domain_config("entity_aliases.yaml")
    except Exception:
        return issuer if " " in issuer else ""
    for item in raw.get("entities", []):
        if isinstance(item, dict) and str(item.get("ticker", "")).upper() == issuer.upper():
            return str(item.get("name", ""))
    return issuer if " " in issuer else ""


def _evidence_facts(prompt: LlmPrompt) -> list[EvidenceFact]:
    """Sentence-evidence facts aligned 1:1 with `prompt.evidence`.

    Entity/period/unit/currency come from the caller's evidence
    context; the denominator is parsed from the evidence formula
    (``Net income / Revenue``); the numeric value is only carried for
    money/count facts, where magnitude wording can be judged — a
    ratio's stated input magnitude is the structured verifier's job.
    """
    facts: list[EvidenceFact] = []
    for index, record in enumerate(prompt.evidence):
        context = prompt.evidence_context[index] if index < len(prompt.evidence_context) else None
        unit = context.unit if context is not None else ""
        value: Decimal | None = None
        if unit not in ("ratio", "x", "points", "percent"):
            try:
                value = Decimal(record.result)
            except InvalidOperation:
                value = None
        denominator = ""
        if "/" in record.formula:
            denominator = record.formula.rsplit("/", 1)[1].strip().lower()
        facts.append(
            EvidenceFact(
                entity=_entity_name(context.issuer if context is not None else ""),
                period=context.period if context is not None else "",
                value=value,
                unit=unit,
                currency=context.currency if context is not None else "",
                denominator=denominator,
                formula=record.formula,
                source=record.source,
            )
        )
    return facts


def _sentence_failures(
    statements: list[ExplanationStatement], facts: list[EvidenceFact]
) -> tuple[str, ...]:
    """Sentence-evidence failures for one LLM draft (P08-010..017).

    Number statements must bind to their evidence fact (entity,
    period, sign, unit/currency/magnitude, denominator, attribution);
    plain/evaluative/causal statements keep link/advice/causality
    checks and are bound by the structured verifier instead.
    """
    bound = [
        BoundSentence(
            text=statement.text,
            evidence_index=statement.evidence_index,
            requires_binding=statement.kind == "number",
        )
        for statement in statements
    ]
    checks = verify_bound_sentences(bound, facts)
    return tuple(failure for check in checks for failure in check.failures)


def _generate_explanation(
    prompt: LlmPrompt,
    fallback_text: str,
    adapter: LlmAdapter | None,
    fallback_cited: list[Evidence] | None = None,
    *,
    quota_required: bool | None = None,
) -> VerifiedExplanation:
    """Run the adapter, verify each draft, assemble the answer.

    The adapter receives only the prompt (verified numbers and the
    question). Every attempt is logged with its NFR-9 record. No
    configured provider, or every provider failing, returns the
    deterministic fallback — never an unverified or fake draft.
    """
    chosen_adapter = (
        None
        if _deterministic_only.get()
        else (adapter if adapter is not None else _default_adapter())
    )
    if chosen_adapter is None:
        _fallback_metrics.record_fallback("no_provider")
        return assemble_explanation([], [], prompt.evidence, fallback_text, fallback_cited)
    # Quota (AUD-002): every default-adapter generation acquires one
    # unit before the first provider attempt, however the adapter was
    # resolved. Callers that resolved the default adapter themselves
    # pass quota_required=True explicitly; an explicitly injected
    # adapter (tests, no real provider call) is exempt. Retries and
    # failover inside this one generation do not recount — see
    # domain/llm_quota.py for the counting semantics.
    if quota_required is None:
        quota_required = adapter is None
    if quota_required and not _llm_quota.try_acquire():
        _fallback_metrics.record_fallback("quota_reached")
        logger.warning("llm daily quota reached; using fallback")
        return assemble_explanation([], [], prompt.evidence, fallback_text, fallback_cited)
    contexts: list[DisplayContext | None] = [
        DisplayContext(
            metric_id=context.metric_id,
            unit=context.unit,
            currency=context.currency,
            metric_name=context.metric_name,
            period_type=context.period_type,
            issuer=context.issuer,
        )
        if context is not None
        else None
        for context in (
            prompt.evidence_context[index] if index < len(prompt.evidence_context) else None
            for index in range(len(prompt.evidence))
        )
    ]
    # Each figure's reporting period travels with its display context
    # so the verifier can block the right figure shown under the
    # wrong year/quarter/date; "" (not available) stays unjudged.
    periods: list[date | str | None] = [
        prompt.evidence_context[index].period if index < len(prompt.evidence_context) else None
        for index in range(len(prompt.evidence))
    ]
    facts = _evidence_facts(prompt)
    # Bounded regeneration (P08-018): a draft blocked by the structured
    # verifier or the sentence-evidence pipeline may be redrafted up to
    # MAX_REGENERATIONS times inside this one quota unit, with only the
    # failure reasons added to the prompt. Unchecked text never streams;
    # after the bound, the deterministic fallback answers.
    draft = None
    explanation = None
    failures: tuple[str, ...] = ()
    for _attempt in range(MAX_REGENERATIONS + 1):
        attempt_prompt = prompt
        if failures:
            note = (
                "Previous draft was blocked by verification: "
                + "; ".join(failures[:5])
                + ". Rewrite using only the verified evidence above."
            )
            attempt_prompt = _dataclass_replace(
                prompt,
                question=f"{prompt.question}\n{note}" if prompt.question else note,
            )
        started = time.perf_counter()
        try:
            draft = chosen_adapter.explain(attempt_prompt)
        except LlmProviderError as exc:
            _fallback_metrics.record_fallback("provider_error")
            response_ms = (time.perf_counter() - started) * 1000
            _log_attempts(chosen_adapter, attempt_prompt, None, response_ms, exc.details)
            return assemble_explanation([], [], prompt.evidence, fallback_text, fallback_cited)
        except Exception:
            # Fault isolation: a broken adapter must not kill the answer
            # when a verified deterministic fallback exists (FR-24).
            _fallback_metrics.record_fallback("model_unavailable")
            logger.exception("llm adapter failed unexpectedly; using fallback")
            return assemble_explanation([], [], prompt.evidence, fallback_text, fallback_cited)
        response_ms = (time.perf_counter() - started) * 1000
        _log_attempts(chosen_adapter, attempt_prompt, draft, response_ms)
        checks = _verify(draft.statements, prompt.evidence, prompt.findings, contexts, periods)
        sentence_failures = _sentence_failures(list(draft.statements), facts)
        explanation = assemble_explanation(
            draft.statements, checks, prompt.evidence, fallback_text, fallback_cited
        )
        if explanation.mode == "llm_verified" and not sentence_failures:
            _fallback_metrics.record_verified()
            break
        failures = (
            sentence_failures
            or tuple(check.reason for check in checks if not check.supported and check.reason)
            or ("draft did not verify",)
        )
        # Keep the blocked draft's claim checks for the inspector, but
        # the displayed text is the deterministic fallback.
        if explanation.mode == "llm_verified":
            explanation = explanation.model_copy(
                update={
                    "answer_text": fallback_text,
                    "mode": "deterministic_fallback",
                    "claims": list(explanation.claims)
                    + [
                        ClaimCheckResult(
                            claim_text="sentence-evidence check",
                            supported=False,
                            reason=failure,
                        )
                        for failure in sentence_failures
                    ],
                    "cited_evidence": list(fallback_cited)
                    if fallback_cited is not None
                    else list(prompt.evidence),
                }
            )
    else:
        _fallback_metrics.record_fallback("verification_blocked")
    if draft is None or explanation is None:  # pragma: no cover - loop always sets both
        return assemble_explanation([], [], prompt.evidence, fallback_text, fallback_cited)
    if explanation.mode != "llm_verified" or not prompt.required_notes:
        return explanation
    missing_notes = [note for note in prompt.required_notes if note not in explanation.answer_text]
    if not missing_notes:
        return explanation
    # Deterministic corrections/notes must survive the LLM path
    # (AUD-003): prepend any the model omitted as plain statements
    # and re-verify the complete final text; if that fails, the
    # deterministic fallback (which already carries the notes) wins.
    final_statements = [
        ExplanationStatement(kind="plain", text=note) for note in missing_notes
    ] + list(draft.statements)
    final_checks = _verify(final_statements, prompt.evidence, prompt.findings, contexts, periods)
    return assemble_explanation(
        final_statements, final_checks, prompt.evidence, fallback_text, fallback_cited
    )


def _statement_context_by_period(db: Session, company_id: str) -> dict[str, tuple[str, str]]:
    """Map period_end ISO -> (statement currency, filed date ISO).

    The fact pack's currency and as-of date come from the validated
    statement behind the figure — never derived from the metric unit
    (a unit of "USD" does not prove the statement currency) and never
    the calculation timestamp. A period with conflicting statement
    currencies maps to ("", filed date): ambiguous means not available.
    Any read failure yields {} (fault isolation; labels fall back to
    period / not available, never a guess).
    """
    context: dict[str, tuple[str, str]] = {}
    try:
        for statement in list_valid_statements(db, company_id):
            key = statement.period_end.isoformat()
            filed = statement.filed_at.date().isoformat()
            existing = context.get(key)
            if existing is None:
                context[key] = (statement.currency, filed)
            elif existing[0] and existing[0] != statement.currency:
                context[key] = ("", max(existing[1], filed))
            else:
                context[key] = (existing[0], max(existing[1], filed))
    except Exception:
        logger.exception("statement context lookup failed; labels fall back")
        return {}
    return context


def build_company_summary(
    results: list[MetricResult],
    findings: list[RiskFinding],
    language: str = "en",
    period_types: dict[int, str | None] | None = None,
) -> SummaryDraft:
    """Build the deterministic plain company summary draft (FR-10/FR-17).

    Latest period first (annual when `period_types` says so), grouped
    plain sentences, formatted figures, risk findings in plain words.
    The caller verifies the statements like any other draft.
    """
    if period_types is None:
        return _build_company_summary(results, findings, language)
    types = period_types
    return _build_company_summary(results, findings, language, lambda result: types.get(id(result)))


def plain_finding_sentence(language: str, finding: RiskFinding) -> str:
    """One triggered finding in plain words (no codes, no raw reason)."""
    return finding_sentence(language, finding)


def _items_match(items: dict[str, Decimal], inputs: dict[str, str]) -> bool:
    """Return True when the Evidence `current.*` inputs are exactly `items`.

    `*_source` inputs are provenance labels, not statement items, so
    they are stripped before comparison (AUD-030).
    """
    observations = {key: value for key, value in inputs.items() if not key.endswith("_source")}
    if set(items) != set(observations):
        return False
    return all(str(value) == observations[key] for key, value in items.items())


def result_period_types(
    db: Session, company_id: str, results: list[MetricResult]
) -> dict[int, str | None]:
    """Recover each result's statement period_type, or None when unknown.

    MetricResult carries no period_type, so the source statement is
    found by matching the result's Evidence `current.*` inputs against
    the validated statements for the same period_end. A result whose
    inputs match exactly one statement's items gets that statement's
    type; anything else stays untyped. A statement load failure leaves
    every result untyped rather than failing the caller.
    """
    try:
        statements = list_valid_statements(db, company_id)
        by_end: dict[date, list[FinancialStatement]] = {}
        for statement in statements:
            by_end.setdefault(statement.period_end, []).append(statement)
    except Exception:
        logger.exception("period-type lookup failed; results stay untyped")
        return {}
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
            if key.startswith("current.") and not key.endswith("_source")
        }
        if not current_inputs:
            period_types[id(result)] = None
            continue
        matched = [
            statement for statement in candidates if _items_match(statement.items, current_inputs)
        ]
        period_types[id(result)] = matched[0].period_type if len(matched) == 1 else None
    return period_types


def check_question_scope(question: str | None) -> VerifiedExplanation | None:
    """Return the scope-declined explanation when `question` is out of scope, else None.

    Keyword-only guard (FR-13): no report is built and no LLM is called,
    so callers that only need the scope decision (M8) use this instead
    of `explain_report`.
    """
    if classify_question(question) is not None:
        return _declined_explanation()
    return None


def validate_company_has_data(db: Session, company_id: str) -> None:
    """Check the company exists and has validated statements, before any read-back.

    Unknown company raises `not_found` (404); a company with no validated
    statements raises `insufficient_data` (422). Checking first means a
    load failure is never misreported as 404 (Step 6 lesson 2).
    """
    try:
        get_company(db, company_id)
        statements = list_valid_statements(db, company_id)
    except ValidationDomainError as exc:
        raise ExplainDomainError(exc.code, exc.status_code) from exc
    if not statements:
        raise ExplainDomainError("insufficient_data", 422)


def verify_statements(
    statements: list[ExplanationStatement],
    evidence: list[Evidence],
    findings: list[RiskFinding] | None = None,
    contexts: list[DisplayContext | None] | None = None,
    periods: list[date | str | None] | None = None,
) -> VerifiedExplanation:
    """Verify a caller-supplied draft against its evidence (no database).

    All-supported drafts are shown as `llm_verified`; any blocked claim
    switches the whole answer to the deterministic evidence template.
    `contexts` aligns by index with `evidence` (metric/unit/currency
    per figure); without it a displayed figure traces only as the
    exact/plain form, never as an invented percent or currency amount.
    `periods` likewise aligns by index and carries each figure's
    reporting period-end, so a wrong year/quarter/date in the text
    blocks; without it a record's period comes only from its own
    evidence inputs or a linked finding, and a figure whose period
    is unknown has its period claims left unjudged, never guessed.
    """
    checks = _verify(statements, evidence, findings, contexts, periods)
    return assemble_explanation(
        list(statements),
        checks,
        list(evidence),
        fallback_for_evidence(evidence),
        # The fallback template lists every evidence record given.
        fallback_cited=list(evidence),
    )


def explain_finding(
    db: Session,
    company_id: str,
    rule_id: str,
    question: str | None = None,
    adapter: LlmAdapter | None = None,
    language: str | None = None,
) -> VerifiedExplanation:
    """Explain one persisted risk finding, verified against its Evidence."""
    declined = check_question_scope(question)
    if declined is not None:
        return declined
    validate_company_has_data(db, company_id)
    try:
        findings = list_latest_findings(db, company_id)
    except RiskDomainError as exc:
        raise ExplainDomainError(exc.code, exc.status_code) from exc
    finding = next((item for item in findings if item.rule_id == rule_id), None)
    if finding is None:
        raise ExplainDomainError("not_found", 404)
    prompt = LlmPrompt(
        subject=f"finding {finding.rule_id} for company {company_id}",
        question=question,
        evidence=[finding.evidence],
        findings=[finding],
        language=language,
        evidence_context=[
            EvidenceContext(
                metric_name=finding.name,
                period=finding.period_end.isoformat(),
                as_of=finding.period_end.isoformat(),
            )
        ],
    )
    return _generate_explanation(
        prompt, fallback_for_finding(finding, language or "en"), adapter, [finding.evidence]
    )


def _latest_metrics_for_prompt(results: list[MetricResult]) -> list[MetricResult]:
    """Select the latest computed period per metric_id so reports fit LLM context.

    Falls back to all latest-period metrics only when none are computed,
    so a report with only unavailable metrics still passes them to the prompt.
    """
    latest: dict[str, MetricResult] = {}
    for result in results:
        existing = latest.get(result.metric_id)
        if existing is None or (result.period_end, result.status == "computed") > (
            existing.period_end,
            existing.status == "computed",
        ):
            latest[result.metric_id] = result
    computed = [result for result in latest.values() if result.status == "computed"]
    return computed or list(latest.values())


def explain_report(
    db: Session,
    company_id: str,
    question: str | None = None,
    adapter: LlmAdapter | None = None,
    language: str | None = None,
) -> VerifiedExplanation:
    """Explain the latest report, verified against every figure's Evidence."""
    declined = check_question_scope(question)
    if declined is not None:
        return declined
    validate_company_has_data(db, company_id)
    try:
        report = build_report(db, company_id)
    except ReportDomainError as exc:
        raise ExplainDomainError(exc.code, exc.status_code) from exc
    evidence: list[Evidence] = []
    context: list[EvidenceContext] = []
    statement_context = _statement_context_by_period(db, company_id)
    latest_metrics: list[MetricResult] = (
        _latest_metrics_for_prompt(report.metrics.results)
        if report.metrics.status == "available"
        else []
    )
    for result in latest_metrics:
        evidence.append(result.evidence)
        # Currency + as-of from the validated statement for this
        # period; absent/ambiguous stays "" -> "not available".
        currency, filed_date = statement_context.get(result.period_end.isoformat(), ("", ""))
        context.append(
            EvidenceContext(
                metric_id=result.metric_id,
                metric_name=result.name,
                period=result.period_end.isoformat(),
                unit=result.unit,
                currency=currency,
                as_of=filed_date or result.period_end.isoformat(),
            )
        )
    findings: list[RiskFinding] = []
    if report.findings.status == "available":
        findings = list(report.findings.findings)
        for finding in findings:
            evidence.append(finding.evidence)
            context.append(
                EvidenceContext(
                    metric_name=finding.name,
                    period=finding.period_end.isoformat(),
                    as_of=finding.period_end.isoformat(),
                )
            )
    if report.peers.status == "available" and report.peers.comparison is not None:
        # A peer median reads in its metric's unit (from the target
        # metric's own result) and the statement currency for its
        # period — never a guessed family or currency.
        unit_by_metric = (
            {result.metric_id: result.unit for result in report.metrics.results}
            if report.metrics.status == "available"
            else {}
        )
        for comparison in report.peers.comparison.comparisons:
            if comparison.status != "comparable":
                continue
            evidence.append(comparison.evidence)
            target_period = comparison.evidence.inputs.get("target_period_end", "")
            peer_currency, _filed = statement_context.get(target_period, ("", ""))
            context.append(
                EvidenceContext(
                    metric_id=comparison.metric_id,
                    metric_name=comparison.name,
                    period=target_period if target_period != "none" else "",
                    unit=unit_by_metric.get(comparison.metric_id, ""),
                    currency=peer_currency,
                    as_of=target_period if target_period != "none" else "",
                )
            )
    if not evidence:
        # A report with no figures to explain falls back, never a guess:
        # the adapter's plain intro alone is not a verified explanation.
        return assemble_explanation([], [], [], fallback_for_report(report, language or "en"), [])
    prompt = LlmPrompt(
        subject=f"analysis report for company {company_id}",
        question=question,
        evidence=evidence,
        findings=findings,
        language=language,
        evidence_context=context,
    )
    # The fallback is the plain company summary; its cited evidence is
    # exactly the evidence the summary sentences were built from.
    summary_results = list(report.metrics.results) if report.metrics.status == "available" else []
    summary = build_company_summary(
        summary_results,
        findings,
        language or "en",
        result_period_types(db, company_id, summary_results),
    )
    fallback_text = summary.text or fallback_for_report(report, language or "en")
    return _generate_explanation(prompt, fallback_text, adapter, list(summary.evidence))


def _normalized_language(language: str | None) -> AssistantLanguage:
    """Resolve an optional language argument to the contract's EN/UR literal."""
    return "ur" if language == "ur" else "en"


def _enrich_contexts(
    db: Session | None,
    company_id: str | None,
    contexts: list[EvidenceContext],
) -> list[EvidenceContext]:
    """Fill missing statement currency and as-of date when DB context is available."""
    if db is None or not company_id or not contexts:
        return contexts
    if all(ctx.currency and ctx.as_of for ctx in contexts):
        return contexts
    statement_context = _statement_context_by_period(db, company_id)
    if not statement_context:
        return contexts
    enriched: list[EvidenceContext] = []
    for ctx in contexts:
        currency, filed_date = statement_context.get(ctx.period, ("", ""))
        enriched.append(
            EvidenceContext(
                metric_id=ctx.metric_id,
                metric_name=ctx.metric_name,
                period=ctx.period,
                unit=ctx.unit,
                currency=ctx.currency or currency,
                as_of=ctx.as_of or filed_date or ctx.period,
                period_type=ctx.period_type,
                issuer=ctx.issuer or company_id,
            )
        )
    return enriched


def explain_evidence(
    *,
    subject: str,
    question: str | None,
    evidence: list[Evidence],
    findings: list[RiskFinding] | None = None,
    contexts: list[EvidenceContext] | None = None,
    language: str | None = None,
    fallback_explanation: VerifiedExplanation | None = None,
    fallback_text: str = "",
    fallback_cited: list[Evidence] | None = None,
    db: Session | None = None,
    company_id: str | None = None,
    adapter: LlmAdapter | None = None,
    required_notes: tuple[str, ...] = (),
) -> VerifiedExplanation:
    """Explain caller-supplied verified evidence with an LLM, falling back safely.

    No configured provider, no evidence, provider error, or a blocked
    claim returns `fallback_explanation` (when supplied) or the
    deterministic evidence fallback — never unverified LLM text.
    """
    resolved_language = _normalized_language(language)
    resolved_fallback_text = (
        fallback_explanation.answer_text
        if fallback_explanation is not None
        else (fallback_text or fallback_for_evidence(evidence))
    )
    resolved_fallback_cited = (
        list(fallback_explanation.cited_evidence)
        if fallback_explanation is not None
        else (list(fallback_cited) if fallback_cited is not None else list(evidence))
    )
    if not evidence:
        if fallback_explanation is not None:
            return fallback_explanation
        return assemble_explanation(
            [], [], [], resolved_fallback_text, resolved_fallback_cited
        ).model_copy(update={"language": resolved_language})
    uses_default_adapter = adapter is None
    chosen_adapter = None if _deterministic_only.get() else (adapter or _default_adapter())
    if chosen_adapter is None:
        if fallback_explanation is not None:
            return fallback_explanation.model_copy(update={"mode": "deterministic_fallback"})
        return assemble_explanation(
            [], [], evidence, resolved_fallback_text, resolved_fallback_cited
        ).model_copy(update={"language": resolved_language})
    enriched_contexts = _enrich_contexts(db, company_id, list(contexts) if contexts else [])
    prompt = LlmPrompt(
        subject=subject,
        question=question,
        evidence=list(evidence),
        findings=list(findings) if findings is not None else [],
        language=resolved_language,
        evidence_context=enriched_contexts,
        required_notes=tuple(required_notes),
    )
    explanation = _generate_explanation(
        prompt,
        resolved_fallback_text,
        chosen_adapter,
        resolved_fallback_cited,
        quota_required=uses_default_adapter,
    )
    return explanation.model_copy(update={"language": resolved_language})


def fallback_metrics_snapshot() -> FallbackSnapshot:
    """Fallback frequency by genuine-failure reason (P08-019)."""
    return _fallback_metrics.snapshot()


def reconcile_profit_change(
    previous: dict[str, Decimal | None],
    current: dict[str, Decimal | None],
    *,
    currency: str = "",
    period_label: str = "",
) -> ProfitReconciliation:
    """Arithmetic profit-decline reconciliation (P08-003..008)."""
    return reconcile_profit(previous, current, currency=currency, period_label=period_label)


def explain_with_pipeline(
    composer: Composer,
    facts: list[EvidenceFact],
    *,
    fallback_text: str,
    issue: str = "this figure",
    period: str = "",
    expertise: str = "general",
    language: str = "en",
    false_premise: bool = False,
    uncertain: bool = False,
) -> PipelineResult:
    """Separated compose/verify pipeline, bounded regeneration (P08-018)."""
    return run_explanation_pipeline(
        composer,
        facts,
        fallback_text=fallback_text,
        issue=issue,
        period=period,
        expertise=expertise,
        language=language,
        false_premise=false_premise,
        uncertain=uncertain,
        metrics=_fallback_metrics,
    )


__all__ = [
    "BoundSentence",
    "Composer",
    "EvidenceContext",
    "EvidenceFact",
    "ExplainDomainError",
    "FallbackMetrics",
    "FallbackSnapshot",
    "PipelineResult",
    "ProfitReconciliation",
    "SentenceCheck",
    "SummaryDraft",
    "build_company_summary",
    "check_question_scope",
    "classify_attribution",
    "explain_with_pipeline",
    "explain_evidence",
    "explain_finding",
    "explain_report",
    "fallback_metrics_snapshot",
    "has_llm_provider",
    "plain_finding_sentence",
    "reconcile_profit_change",
    "result_period_types",
    "validate_company_has_data",
    "verify_bound_sentences",
    "verify_statements",
]
