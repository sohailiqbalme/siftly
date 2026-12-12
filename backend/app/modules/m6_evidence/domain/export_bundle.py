# m6_evidence — build the portable evidence bundle for one saved report.

"""Pure assembly of an `EvidenceBundle` from a persisted `CompanyReport`.

The report snapshot is the source of truth for figures: values, formula
text/version and the current/prior input values come from the frozen
Evidence records inside the snapshot, never re-read from live tables.
Validated statements (read through the M2 public API by the caller)
only enrich provenance — filing reference, period, filed date, source
concept — and supply the prior2 inputs the Evidence record does not
carry (the Piotroski three-period inputs), so the bundle recomputes
standalone. A statement that cannot be matched leaves filed dates
empty (honestly unknown), never guessed.

D99: the raw close never enters the bundle. Price inputs keep the
``"withheld"`` marker and only the price labelling (provider, as-of
trade date, currency, adjustment) is exported.
"""

from collections.abc import Sequence
from datetime import date, datetime

from app.contracts.canonical import Company, FinancialStatement
from app.contracts.evidence import WITHHELD_INPUT_VALUE, Evidence
from app.contracts.export_bundle import (
    BundleCompany,
    BundleEvidence,
    BundleFinding,
    BundleInput,
    BundleMetric,
    BundleStatement,
    BundleValidation,
    EvidenceBundle,
    PriceProvenance,
)
from app.contracts.metrics import MetricResult
from app.contracts.report import CompanyReport
from app.contracts.risk import RiskFinding
from app.modules.m6_evidence.domain.figure_ids import finding_figure_id, metric_figure_id

_PRICE_PROVENANCE_KEYS = {
    "share_price_provider": "provider",
    "share_price_currency": "currency",
    "share_price_adjustment": "adjustment",
    "share_price_exchange_mic": "exchange_mic",
    "share_price_market_code": "market_code",
}


def _evidence_summary(evidence: Evidence) -> BundleEvidence:
    return BundleEvidence(
        source=evidence.source,
        filing_or_field=evidence.filing_or_field,
        formula=evidence.formula,
        timestamp=evidence.timestamp,
        version=evidence.version,
        result=evidence.result,
        output_label=evidence.output_label,
    )


def _match_statement(
    statements: Sequence[FinancialStatement],
    filing_reference: str,
    period_end: date,
) -> FinancialStatement | None:
    """The validated statement a figure's Evidence points at, or None.

    Matched on filing reference + period end; ties break to the latest
    filed statement, then statement id, so the choice is deterministic.
    """
    matches = [
        stmt
        for stmt in statements
        if stmt.filing_reference == filing_reference and stmt.period_end == period_end
    ]
    if not matches:
        return None
    return sorted(matches, key=lambda s: (s.filed_at, s.statement_id))[-1]


def _prior_statements(
    statements: Sequence[FinancialStatement],
    current: FinancialStatement,
) -> tuple[FinancialStatement | None, FinancialStatement | None]:
    """Previous two statements of the same period type, as the engine saw them."""
    earlier = sorted(
        (
            stmt
            for stmt in statements
            if stmt.period_type == current.period_type and stmt.period_end < current.period_end
        ),
        key=lambda s: (s.period_end, s.filed_at, s.statement_id),
    )
    # One statement per period end: the latest filed wins (restatement).
    by_period: dict[date, FinancialStatement] = {}
    for stmt in earlier:
        by_period[stmt.period_end] = stmt
    ordered = [by_period[period] for period in sorted(by_period)]
    prior = ordered[-1] if ordered else None
    prior2 = ordered[-2] if len(ordered) >= 2 else None
    return prior, prior2


def _statement_inputs(
    statement: FinancialStatement | None,
    role: str,
    evidence_values: dict[str, str],
    evidence_sources: dict[str, str],
) -> list[BundleInput]:
    """Inputs for one period role: frozen Evidence values win over live rows."""
    names = sorted(set(evidence_values) | (set(statement.items) if statement else set()))
    inputs: list[BundleInput] = []
    for name in names:
        if name == "share_price":
            continue  # handled as the withheld price input, never a value
        if name in evidence_values:
            value = evidence_values[name]
        elif statement is not None and name in statement.items:
            value = str(statement.items[name])
        else:  # pragma: no cover - names come from one of the two maps
            continue
        concept = evidence_sources.get(name, "")
        if not concept and statement is not None:
            concept = statement.item_sources.get(name, "")
        inputs.append(
            BundleInput(
                name=name,
                value=value,
                role=role,  # type: ignore[arg-type]
                source_filing=statement.filing_reference if statement else "",
                period_end=statement.period_end if statement else None,
                filed_at=statement.filed_at if statement else None,
                provider=statement.provider if statement else "",
                source_concept=concept,
            )
        )
    return inputs


def _split_evidence_inputs(
    evidence: Evidence,
) -> tuple[dict[str, str], dict[str, str], dict[str, str], dict[str, str]]:
    """Split frozen Evidence inputs into current/prior values and sources."""
    current: dict[str, str] = {}
    prior: dict[str, str] = {}
    current_sources: dict[str, str] = {}
    prior_sources: dict[str, str] = {}
    for key, value in evidence.inputs.items():
        for prefix, values, sources in (
            ("current.", current, current_sources),
            ("prior.", prior, prior_sources),
        ):
            if key.startswith(prefix):
                name = key[len(prefix) :]
                if name.endswith("_source"):
                    sources[name[: -len("_source")]] = value
                else:
                    values[name] = value
    return current, prior, current_sources, prior_sources


def _price_provenance(evidence: Evidence) -> PriceProvenance | None:
    """Price labelling from the Evidence provenance keys, or None."""
    provider = evidence.inputs.get("share_price_provider", "")
    trade_date_raw = evidence.inputs.get("share_price_trade_date", "")
    if not provider or not trade_date_raw:
        return None
    try:
        trade_date = date.fromisoformat(trade_date_raw)
    except ValueError:
        return None
    fields: dict[str, object] = {"provider": provider, "trade_date": trade_date}
    for key, field in _PRICE_PROVENANCE_KEYS.items():
        if key in evidence.inputs and field != "provider":
            fields[field] = evidence.inputs[key]
    retrieved = evidence.inputs.get("share_price_retrieved_at")
    if retrieved:
        fields["retrieved_at"] = retrieved
    return PriceProvenance.model_validate(fields)


def _bundle_metric(
    result: MetricResult,
    statements: Sequence[FinancialStatement],
) -> BundleMetric:
    current_stmt = _match_statement(statements, result.evidence.filing_or_field, result.period_end)
    prior_stmt: FinancialStatement | None = None
    prior2_stmt: FinancialStatement | None = None
    if current_stmt is not None:
        prior_stmt, prior2_stmt = _prior_statements(statements, current_stmt)
    current_values, prior_values, current_sources, prior_sources = _split_evidence_inputs(
        result.evidence
    )
    inputs = _statement_inputs(current_stmt, "current", current_values, current_sources)
    inputs += _statement_inputs(prior_stmt, "prior", prior_values, prior_sources)
    # Prior2 values are not frozen in Evidence; the validated statement
    # supplies them (Piotroski needs three periods to recompute).
    inputs += _statement_inputs(prior2_stmt, "prior2", {}, {})
    provenance = _price_provenance(result.evidence)
    if "share_price" in result.evidence.inputs or provenance is not None:
        inputs.append(
            BundleInput(
                name="share_price",
                value=WITHHELD_INPUT_VALUE,
                role="price",
                source_filing="",
                period_end=provenance.trade_date if provenance else None,
                filed_at=None,
                provider=provenance.provider if provenance else "",
                source_concept="",
            )
        )
    return BundleMetric(
        figure_id=metric_figure_id(result.metric_id, result.period_end),
        metric_id=result.metric_id,
        name=result.name,
        period_end=result.period_end,
        status=result.status,
        value=str(result.value) if result.value is not None else None,
        unit=result.unit,
        reason=result.reason,
        formula=result.evidence.formula,
        formula_version=result.version,
        previous_value=(str(result.previous_value) if result.previous_value is not None else None),
        change=str(result.change) if result.change is not None else None,
        direction=result.direction,
        inputs=inputs,
        price_provenance=provenance,
        evidence=_evidence_summary(result.evidence),
    )


def _bundle_finding(finding: RiskFinding) -> BundleFinding:
    inputs = [
        BundleInput(
            name=key,
            value=WITHHELD_INPUT_VALUE if key == "share_price" else value,
            role="current",
            source_filing=finding.evidence.filing_or_field,
            period_end=finding.period_end,
            provider=finding.evidence.source,
        )
        for key, value in sorted(finding.evidence.inputs.items())
    ]
    return BundleFinding(
        figure_id=finding_figure_id(finding.rule_id),
        finding_id=finding.finding_id,
        rule_id=finding.rule_id,
        name=finding.name,
        period_end=finding.period_end,
        label=finding.label,
        triggered=finding.triggered,
        threshold_version=finding.threshold_version,
        affected_periods=list(finding.affected_periods),
        reason=finding.reason,
        inputs=inputs,
        evidence=_evidence_summary(finding.evidence),
    )


def build_evidence_bundle(
    report: CompanyReport,
    company: Company,
    statements: Sequence[FinancialStatement],
    *,
    exported_at: datetime,
) -> EvidenceBundle:
    """Assemble the export bundle for one persisted report snapshot."""
    ordered_statements = sorted(
        statements, key=lambda s: (s.period_end, s.filed_at, s.statement_id)
    )
    return EvidenceBundle(
        exported_at=exported_at,
        report_id=report.report_id,
        snapshot_id=report.report_id,
        report_created_at=report.created_at,
        company=BundleCompany(
            company_id=company.company_id,
            name=company.name,
            sector=company.sector,
            market_code=company.market_code,
        ),
        metrics_status=report.metrics.status,
        metrics_reason=report.metrics.reason,
        metrics=[_bundle_metric(row, ordered_statements) for row in report.metrics.results],
        findings_status=report.findings.status,
        findings_reason=report.findings.reason,
        findings=[_bundle_finding(row) for row in report.findings.findings],
        peers_status=report.peers.status,
        peers_reason=report.peers.reason,
        peers=report.peers.comparison,
        validation=BundleValidation(
            status=report.data_quality.status,
            reason=report.data_quality.reason,
            data_quality=report.data_quality.report,
            provenance_complete=report.data_quality.provenance_complete,
            provenance_gaps=list(report.data_quality.provenance_gaps),
            statements=[
                BundleStatement(
                    statement_id=stmt.statement_id,
                    filing_type=stmt.filing_type,
                    filing_reference=stmt.filing_reference,
                    period_end=stmt.period_end,
                    period_type=stmt.period_type,
                    filed_at=stmt.filed_at,
                    provider=stmt.provider,
                    currency=stmt.currency,
                )
                for stmt in ordered_statements
            ],
        ),
    )
