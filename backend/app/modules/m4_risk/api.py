# m4_risk — public Python facade. Other modules import only this file.

from sqlalchemy.orm import Session

from app.contracts.canonical import Company, DataQualityReport
from app.contracts.metrics import MetricResult
from app.contracts.risk import RiskFinding
from app.modules.m2_validation.api import (
    ValidationDomainError,
    get_company,
    get_latest_report,
    list_valid_statements,
    load_company_bundle,
)
from app.modules.m3_analysis.api import AnalysisDomainError, calculate_metrics
from app.modules.m4_risk import repository
from app.modules.m4_risk.domain.engine import (
    RULE_FUNCTIONS,
    evaluate_all_rules,
    evaluate_one_rule,
)
from app.modules.m4_risk.domain.errors import RiskDomainError
from app.modules.m4_risk.domain.inputs import RuleInputs
from app.modules.m4_risk.domain.thresholds import load_thresholds


def _load_rule_inputs(db: Session, company_id: str) -> RuleInputs:
    """Load validated statements, fresh metrics and the FR-3 report for `company_id`.

    Only the latest `period_type` is evaluated, so annual and quarterly
    periods never mix. Metric results are matched to statements by
    `period_end` (the same matching M3 read-back uses); annual and
    quarterly filings sharing one period-end date are not distinguished.
    A company with no validated statements raises `insufficient_data` —
    there is no period to attach a finding to, and the API never invents one.
    """
    try:
        get_company(db, company_id)
        bundle = load_company_bundle(db, company_id)
        statements = list_valid_statements(db, company_id, bundle=bundle)
        results = calculate_metrics(db, company_id, bundle=bundle)
    except (ValidationDomainError, AnalysisDomainError) as exc:
        raise RiskDomainError(exc.code, exc.status_code) from exc
    if not statements:
        raise RiskDomainError("insufficient_data", 422)
    latest_type = statements[-1].period_type
    typed_statements = [stmt for stmt in statements if stmt.period_type == latest_type]
    typed_ends = {stmt.period_end for stmt in typed_statements}
    typed_results = [result for result in results if result.period_end in typed_ends]
    latest_end = typed_statements[-1].period_end
    latest_metrics = {
        result.metric_id: result for result in typed_results if result.period_end == latest_end
    }
    grouped: dict[str, list[MetricResult]] = {}
    for result in sorted(typed_results, key=lambda r: (r.metric_id, r.period_end)):
        grouped.setdefault(result.metric_id, []).append(result)
    history = {metric_id: tuple(group) for metric_id, group in grouped.items()}
    try:
        report: DataQualityReport | None = get_latest_report(db, company_id)
    except ValidationDomainError:
        report = None
    return RuleInputs(
        company_id=company_id,
        period_end=latest_end,
        metrics=latest_metrics,
        metric_history=history,
        current_statement=typed_statements[-1],
        prior_statement=typed_statements[-2] if len(typed_statements) >= 2 else None,
        validation_report=report,
        thresholds=load_thresholds(),
    )


def evaluate_rules(db: Session, company_id: str) -> list[RiskFinding]:
    """Evaluate all 8 catalogue rules for `company_id` from validated data only."""
    return evaluate_all_rules(_load_rule_inputs(db, company_id))


def evaluate_rule(db: Session, company_id: str, rule_id: str) -> RiskFinding:
    """Evaluate one catalogue rule for `company_id` or raise 404 for an unknown rule.

    The rule id is checked before inputs are loaded, so a failure while
    loading (for example a malformed thresholds config raising ValueError)
    is never misreported as "rule not found".
    """
    if rule_id not in RULE_FUNCTIONS:
        raise RiskDomainError("not_found", 404)
    return evaluate_one_rule(rule_id, _load_rule_inputs(db, company_id))


def evaluate_and_persist_rules(db: Session, company_id: str) -> tuple[str, list[RiskFinding]]:
    """Evaluate all 8 rules and persist them under a new snapshot id (never an edit)."""
    findings = evaluate_rules(db, company_id)
    snapshot_id = repository.save_findings(db, company_id, findings)
    return snapshot_id, findings


def list_latest_findings(
    db: Session,
    company_id: str,
    *,
    company: Company | None = None,
) -> list[RiskFinding]:
    """Return the latest persisted risk findings for `company_id` or raise 404.

    Pass a company already verified by the caller to skip the repeat
    existence check; when omitted the company is looked up here.
    """
    if company is None:
        try:
            get_company(db, company_id)
        except ValidationDomainError as exc:
            raise RiskDomainError(exc.code, exc.status_code) from exc
    elif company.company_id != company_id:
        raise RiskDomainError("not_found", 404)
    findings = repository.list_latest_findings(db, company_id)
    if not findings:
        raise RiskDomainError("not_found", 404)
    return findings


__all__ = [
    "RiskDomainError",
    "evaluate_and_persist_rules",
    "evaluate_rule",
    "evaluate_rules",
    "list_latest_findings",
]
