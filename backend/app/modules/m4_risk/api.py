# m4_risk — public Python facade. Other modules import only this file.

from datetime import date

from sqlalchemy.orm import Session

from app.contracts.canonical import Company, DataQualityReport
from app.contracts.metrics import MetricResult
from app.contracts.risk import RiskFinding
from app.core.config import load_domain_config
from app.core.config import settings as app_settings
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


def _price_data_state() -> tuple[str, str]:
    """Provider state category only — never a key value (AUD-028).

    Resolved the same way composition does: env selection over
    config/providers.yaml. ``none`` is provider_disabled (the shipped
    default), a known provider without its key is missing_credentials,
    a configured provider is available (stale/unavailable/corrupt are
    judged from the validation report itself).
    """
    settings = app_settings
    provider = settings.price_provider.strip().lower()
    if not provider:
        try:
            providers = load_domain_config("providers.yaml")
            price_cfg = providers.get("price") if isinstance(providers, dict) else None
            provider = (
                str(price_cfg.get("provider", "none")).strip().lower()
                if isinstance(price_cfg, dict)
                else "none"
            )
        except Exception:  # config unreadable: state unknown, never guessed
            return "unknown", "price provider configuration could not be read"
    if provider in ("", "none"):
        return "provider_disabled", "price.provider is none in configuration"
    if provider == "twelve_data":
        present = bool(settings.twelve_data_api_key.get_secret_value().strip())
    elif provider == "massive":
        present = bool(settings.massive_api_key.get_secret_value().strip())
    else:
        return "invalid", f"unknown price provider selection: {provider}"
    if not present:
        return "missing_credentials", f"{provider} selected but its key is not configured"
    return "available", f"{provider} configured"


def _is_consecutive(previous_end: date, current_end: date, period_type: str) -> bool:
    low, high = (300, 430) if period_type == "annual" else (60, 120)
    return low <= (current_end - previous_end).days <= high


def _load_rule_inputs(db: Session, company_id: str) -> RuleInputs:
    """Load validated statements, fresh metrics and the FR-3 report for `company_id`.

    Only the latest `period_type` is evaluated, so annual and quarterly
    periods never mix. Metric results are matched by metric + period_end
    + period_type + duration kind from the single fresh calculation run
    (one run identity, so no snapshot mixing); a same-date annual and
    quarterly result are distinguished by period_type/duration. The
    prior statement is supplied only when immediately consecutive —
    otherwise direction rules get an explicit gap reason (AUD-009).
    A company with no validated statements raises `insufficient_data` —
    there is no period to attach a finding to, and the API never invents one.
    """
    try:
        company = get_company(db, company_id)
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
    typed_results = [
        result
        for result in results
        if result.period_end in typed_ends and result.period_type == latest_type
    ]
    latest_end = typed_statements[-1].period_end
    duration_kind = "annual" if latest_type == "annual" else "quarterly"
    latest_metrics = {
        result.metric_id: result
        for result in typed_results
        if result.period_end == latest_end and result.duration_kind == duration_kind
    }
    grouped: dict[str, list[MetricResult]] = {}
    for result in sorted(typed_results, key=lambda r: (r.metric_id, r.period_end)):
        grouped.setdefault(result.metric_id, []).append(result)
    history = {metric_id: tuple(group) for metric_id, group in grouped.items()}
    try:
        report: DataQualityReport | None = get_latest_report(db, company_id)
    except ValidationDomainError:
        report = None
    prior_statement = None
    prior_gap_reason = None
    if len(typed_statements) >= 2:
        candidate = typed_statements[-2]
        if _is_consecutive(candidate.period_end, latest_end, latest_type):
            prior_statement = candidate
        else:
            prior_gap_reason = (
                f"prior {latest_type} period ended {candidate.period_end.isoformat()} "
                f"and the current period ended {latest_end.isoformat()}; they are "
                "not consecutive periods, so the intervening period is missing "
                "and direction rules cannot be judged across the gap"
            )
    price_state, price_detail = _price_data_state()
    return RuleInputs(
        company_id=company_id,
        period_end=latest_end,
        sector=company.sector,
        period_type=latest_type,
        duration_kind=duration_kind,
        prior_gap_reason=prior_gap_reason,
        price_data_state=price_state,
        price_data_detail=price_detail,
        metrics=latest_metrics,
        metric_history=history,
        current_statement=typed_statements[-1],
        prior_statement=prior_statement,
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
