"""M7 explain-verify public Python facade. Other modules import only this file."""

import time
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.contracts.assistant import ExplanationStatement, VerifiedExplanation
from app.contracts.evidence import Evidence
from app.contracts.risk import RiskFinding
from app.modules.m2_validation.api import (
    ValidationDomainError,
    get_company,
    list_valid_statements,
)
from app.modules.m4_risk.api import RiskDomainError, list_latest_findings
from app.modules.m6_evidence.api import ReportDomainError, build_report
from app.modules.m7_explain_verify.adapters.fake_llm_adapter import FakeLlmAdapter
from app.modules.m7_explain_verify.adapters.llm_adapter import LlmAdapter, LlmPrompt
from app.modules.m7_explain_verify.domain.call_log import log_llm_call
from app.modules.m7_explain_verify.domain.errors import ExplainDomainError
from app.modules.m7_explain_verify.domain.explanation import assemble_explanation
from app.modules.m7_explain_verify.domain.fallback import (
    fallback_for_evidence,
    fallback_for_finding,
    fallback_for_report,
)
from app.modules.m7_explain_verify.domain.scope_guard import (
    DECLINE_TEXT,
    classify_question,
)
from app.modules.m7_explain_verify.domain.verifier import verify_statements as _verify


def _declined_explanation() -> VerifiedExplanation:
    """The scope-declined answer (FR-13): decline and say what is possible."""
    return VerifiedExplanation(
        answer_text=DECLINE_TEXT,
        mode="scope_declined",
        claims=[],
        cited_evidence=[],
        generated_at=datetime.now(UTC),
    )


def _generate_explanation(
    prompt: LlmPrompt,
    fallback_text: str,
    adapter: LlmAdapter | None,
) -> VerifiedExplanation:
    """Run one adapter call, verify the draft, assemble the answer.

    The adapter receives only the prompt (verified numbers and the
    question). Every call is logged with its NFR-9 record.
    """
    chosen_adapter = adapter if adapter is not None else FakeLlmAdapter()
    started = time.perf_counter()
    draft = chosen_adapter.explain(prompt)
    response_ms = (time.perf_counter() - started) * 1000
    log_llm_call(chosen_adapter.describe_call(prompt, draft, response_ms))
    checks = _verify(draft.statements, prompt.evidence, prompt.findings)
    return assemble_explanation(draft.statements, checks, prompt.evidence, fallback_text)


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
) -> VerifiedExplanation:
    """Verify a caller-supplied draft against its evidence (no database).

    All-supported drafts are shown as `llm_verified`; any blocked claim
    switches the whole answer to the deterministic evidence template.
    """
    checks = _verify(statements, evidence, findings)
    return assemble_explanation(
        list(statements), checks, list(evidence), fallback_for_evidence(evidence)
    )


def explain_finding(
    db: Session,
    company_id: str,
    rule_id: str,
    question: str | None = None,
    adapter: LlmAdapter | None = None,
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
    )
    return _generate_explanation(prompt, fallback_for_finding(finding), adapter)


def explain_report(
    db: Session,
    company_id: str,
    question: str | None = None,
    adapter: LlmAdapter | None = None,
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
    if report.metrics.status == "available":
        evidence.extend(result.evidence for result in report.metrics.results)
    findings: list[RiskFinding] = []
    if report.findings.status == "available":
        findings = list(report.findings.findings)
        evidence.extend(finding.evidence for finding in findings)
    if report.peers.status == "available" and report.peers.comparison is not None:
        evidence.extend(comparison.evidence for comparison in report.peers.comparison.comparisons)
    if not evidence:
        # A report with no figures to explain falls back, never a guess:
        # the adapter's plain intro alone is not a verified explanation.
        return assemble_explanation([], [], [], fallback_for_report(report))
    prompt = LlmPrompt(
        subject=f"analysis report for company {company_id}",
        question=question,
        evidence=evidence,
        findings=findings,
    )
    return _generate_explanation(prompt, fallback_for_report(report), adapter)


__all__ = [
    "ExplainDomainError",
    "check_question_scope",
    "explain_finding",
    "explain_report",
    "validate_company_has_data",
    "verify_statements",
]
