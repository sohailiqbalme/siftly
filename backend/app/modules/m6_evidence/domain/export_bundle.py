# m6_evidence — build the portable evidence bundle for one saved report.

"""Pure assembly of an `EvidenceBundle` from a persisted `CompanyReport`.

RM-08 / AUD-023 zero-live-join: export reads the frozen snapshot only.
Filed dates, the statement list (all periods incl. prior2), formula
versions, lineage and citations were frozen into
``report.provenance`` at assembly time; this module never receives or
reads live M2 statements, so a later restatement cannot change an
exported snapshot. Legacy snapshots stored before RM-08 carry no
frozen provenance: they export with explicit
``provenance_state="unknown"`` and empty filed dates — never backfilled
from live rows.

D99: the raw close never enters the bundle. Price inputs keep the
``"withheld"`` marker and only the price labelling (provider, as-of
trade date, currency, adjustment) is exported.
"""

from collections.abc import Sequence
from datetime import date, datetime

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
from app.contracts.provenance import FrozenStatement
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
        fact_kind=evidence.fact_kind or "derived",
    )


def _match_statement(
    statements: Sequence[FrozenStatement],
    filing_reference: str,
    period_end: date,
) -> FrozenStatement | None:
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
    statements: Sequence[FrozenStatement],
    current: FrozenStatement,
) -> tuple[FrozenStatement | None, FrozenStatement | None]:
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
    by_period: dict[date, FrozenStatement] = {}
    for stmt in earlier:
        by_period[stmt.period_end] = stmt
    ordered = [by_period[period] for period in sorted(by_period)]
    prior = ordered[-1] if ordered else None
    prior2 = ordered[-2] if len(ordered) >= 2 else None
    return prior, prior2


def _statement_inputs(
    statement: FrozenStatement | None,
    role: str,
    evidence_values: dict[str, str],
    evidence_sources: dict[str, str],
) -> list[BundleInput]:
    """Inputs for one period role, from frozen Evidence values only.

    The frozen statement (when the snapshot froze one) enriches
    provenance — filing, period, filed date, provider, source concept.
    With no frozen statement (legacy snapshot) the input stays
    explicit-unknown; live rows are never consulted (AUD-023).
    """
    inputs: list[BundleInput] = []
    for name in sorted(evidence_values):
        if name == "share_price":
            continue  # handled as the withheld price input, never a value
        concept = evidence_sources.get(name, "")
        if not concept and statement is not None:
            concept = statement.item_sources.get(name, "")
        inputs.append(
            BundleInput(
                name=name,
                value=evidence_values[name],
                role=role,  # type: ignore[arg-type]
                source_filing=statement.filing_reference if statement else "",
                period_end=statement.period_end if statement else None,
                filed_at=statement.filed_at if statement else None,
                provider=statement.provider if statement else "",
                source_concept=concept,
                fact_kind="provider_fact",
                provenance_state="known" if statement else "unknown",
                source_url=statement.source_url if statement else "",
                link_status=statement.link_status if statement else "",
                link_reason=statement.link_reason if statement else "",
            )
        )
    return inputs


def _split_evidence_inputs(
    evidence: Evidence,
) -> tuple[
    dict[str, str],
    dict[str, str],
    dict[str, str],
    dict[str, str],
    dict[str, str],
    dict[str, str],
]:
    """Split frozen Evidence inputs into current/prior/prior2 values+sources."""
    current: dict[str, str] = {}
    prior: dict[str, str] = {}
    prior2: dict[str, str] = {}
    current_sources: dict[str, str] = {}
    prior_sources: dict[str, str] = {}
    prior2_sources: dict[str, str] = {}
    for key, value in evidence.inputs.items():
        for prefix, values, sources in (
            ("current.", current, current_sources),
            ("prior.", prior, prior_sources),
            ("prior2.", prior2, prior2_sources),
        ):
            if key.startswith(prefix):
                name = key[len(prefix) :]
                if name.endswith("_source"):
                    sources[name[: -len("_source")]] = value
                else:
                    values[name] = value
    return current, prior, current_sources, prior_sources, prior2, prior2_sources


def _parse_period_end(raw: str | None) -> date | None:
    """Parse a frozen ISO period-end line, or None when absent/invalid."""
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _snapshot_metric(
    results: Sequence[MetricResult],
    metric_id: str,
    period_end: date,
    period_type: str | None,
) -> MetricResult | None:
    """The snapshot figure for one metric/period, deterministically chosen.

    Annual and quarterly figures for the same metric can share a period
    end, so a known period type must match exactly; an unknown period
    type (legacy rows) matches only when exactly one candidate exists,
    never by guessing between two.
    """
    candidates = [
        row
        for row in results
        if row.metric_id == metric_id
        and row.period_end == period_end
        and (period_type is None or row.period_type == period_type)
    ]
    if period_type is None and len(candidates) != 1:
        return None
    if not candidates:
        return None
    return sorted(candidates, key=lambda row: (row.period_type or "", row.metric_id))[0]


def _frozen_prior2_inputs(
    result: MetricResult,
    results: Sequence[MetricResult],
    statements: Sequence[FrozenStatement] = (),
) -> list[BundleInput] | None:
    """Prior2 inputs frozen inside the snapshot, or None when not frozen.

    The engine records ``prior_period_end`` only when a consecutive
    prior period actually fed the figure, so chaining that frozen line
    through the snapshot's own prior-period figure reaches exactly the
    prior2 period the engine used — and that figure's frozen
    ``prior.*`` inputs are the prior2 statement values, byte for byte.
    The prior2 period's own figure, when present, supplies the filing
    reference, provider and source concepts. Filed date is not frozen
    anywhere in a snapshot, so it stays honestly empty.
    """
    prior_period_end = _parse_period_end(result.evidence.inputs.get("prior_period_end"))
    if prior_period_end is None:
        return None
    prior_result = _snapshot_metric(results, result.metric_id, prior_period_end, result.period_type)
    if prior_result is None:
        return None
    prior2_period_end = _parse_period_end(prior_result.evidence.inputs.get("prior_period_end"))
    if prior2_period_end is None:
        return None
    _, values, _, sources, _, _ = _split_evidence_inputs(prior_result.evidence)
    # Duration/derivation lines describe the inputs; they are not
    # formula inputs and never fed the prior2 side of a formula.
    values = {
        name: value
        for name, value in values.items()
        if not name.endswith(("_duration", "_derivation"))
    }
    if not values:
        return None
    donor = _snapshot_metric(results, result.metric_id, prior2_period_end, result.period_type)
    source_filing = donor.evidence.filing_or_field if donor is not None else ""
    provider = donor.evidence.source if donor is not None else ""
    frozen_stmt = _match_statement(statements, source_filing, prior2_period_end)
    if donor is not None:
        _, _, donor_sources, _, _, _ = _split_evidence_inputs(donor.evidence)
        sources = {**donor_sources, **sources}
    return [
        BundleInput(
            name=name,
            value=values[name],
            role="prior2",
            source_filing=source_filing,
            period_end=prior2_period_end,
            filed_at=frozen_stmt.filed_at if frozen_stmt else None,
            provider=provider,
            source_concept=sources.get(name, ""),
            fact_kind="provider_fact",
            provenance_state="known" if frozen_stmt else "unknown",
        )
        for name in sorted(values)
        if name != "share_price"
    ]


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
    statements: Sequence[FrozenStatement],
    results: Sequence[MetricResult],
) -> BundleMetric:
    current_stmt = _match_statement(statements, result.evidence.filing_or_field, result.period_end)
    prior_stmt: FrozenStatement | None = None
    if current_stmt is not None:
        prior_stmt, _prior2_stmt = _prior_statements(statements, current_stmt)
    (
        current_values,
        prior_values,
        current_sources,
        prior_sources,
        prior2_values,
        prior2_sources,
    ) = _split_evidence_inputs(result.evidence)
    # A live prior statement may enrich provenance only when it is the
    # period the snapshot froze; a different live period (restatement,
    # newly stored period) must not relabel frozen prior inputs.
    frozen_prior_period = _parse_period_end(result.evidence.inputs.get("prior_period_end"))
    if (
        frozen_prior_period is not None
        and prior_stmt is not None
        and prior_stmt.period_end != frozen_prior_period
    ):
        prior_stmt = None
    inputs = _statement_inputs(current_stmt, "current", current_values, current_sources)
    inputs += _statement_inputs(prior_stmt, "prior", prior_values, prior_sources)
    # Prior2 (AUD-023): frozen only — the figure's own prior2.* inputs,
    # else the snapshot's earlier-period Evidence chain. Legacy
    # snapshots with no frozen chain export no prior2 inputs and stay
    # explicit-unknown; live statements are never a fallback.
    if prior2_values:
        prior2_period = _parse_period_end(result.evidence.inputs.get("prior2_period_end"))
        prior2_stmt = (
            next((st for st in statements if st.period_end == prior2_period), None)
            if prior2_period is not None
            else None
        )
        inputs += [
            BundleInput(
                name=name,
                value=prior2_values[name],
                role="prior2",
                source_filing=prior2_stmt.filing_reference if prior2_stmt else "",
                period_end=prior2_period,
                filed_at=prior2_stmt.filed_at if prior2_stmt else None,
                provider=prior2_stmt.provider if prior2_stmt else "",
                source_concept=prior2_sources.get(name, ""),
                fact_kind="provider_fact",
                provenance_state="known" if prior2_stmt else "unknown",
            )
            for name in sorted(prior2_values)
            if name != "share_price"
        ]
    else:
        frozen_prior2 = _frozen_prior2_inputs(result, results, statements)
        if frozen_prior2 is not None:
            inputs += frozen_prior2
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
        fact_kind=result.evidence.fact_kind or "derived",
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
        fact_kind=finding.evidence.fact_kind or "project_rule",
        reason=finding.reason,
        inputs=inputs,
        evidence=_evidence_summary(finding.evidence),
    )


def build_evidence_bundle(
    report: CompanyReport,
    *,
    exported_at: datetime,
) -> EvidenceBundle:
    """Assemble the export bundle from the frozen snapshot only.

    No live company/statement rows are accepted or read (AUD-023).
    Legacy snapshots without frozen provenance export explicit unknown.
    """
    frozen = report.provenance
    known = frozen is not None and frozen.provenance_state == "known"
    statements = list(frozen.statements) if known and frozen else []
    ordered_statements = sorted(
        statements, key=lambda s: (s.period_end, s.filed_at, s.statement_id)
    )
    if frozen is not None and frozen.company is not None:
        company = BundleCompany(
            company_id=frozen.company.company_id,
            name=frozen.company.name,
            sector=frozen.company.sector,
            market_code=frozen.company.market_code,
        )
    elif report.company_name:
        company = BundleCompany(
            company_id=report.company_id,
            name=report.company_name,
            sector=report.sector or "unknown",
            market_code=report.market_code or "unknown",
        )
    else:
        company = BundleCompany(
            company_id=report.company_id,
            name="unknown",
            sector="unknown",
            market_code="unknown",
        )
    unknown_reason = ""
    if not known:
        unknown_reason = (
            frozen.unknown_reason
            if frozen is not None and frozen.unknown_reason
            else "legacy snapshot stored before frozen provenance (RM-08); "
            "filed dates and the statement list were not frozen and are "
            "explicitly unknown, not backfilled from live rows"
        )
    return EvidenceBundle(
        exported_at=exported_at,
        report_id=report.report_id,
        snapshot_id=report.report_id,
        report_created_at=report.created_at,
        company=company,
        metrics_status=report.metrics.status,
        metrics_reason=report.metrics.reason,
        metrics=[
            _bundle_metric(row, ordered_statements, report.metrics.results)
            for row in report.metrics.results
        ],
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
            provenance_complete=report.data_quality.provenance_complete and known,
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
                    version=stmt.version,
                    supersedes_statement_id=stmt.supersedes_statement_id,
                    jurisdiction=stmt.jurisdiction,
                    source_id=stmt.source_id,
                    source_url=stmt.source_url,
                    link_status=stmt.link_status,
                    link_reason=stmt.link_reason,
                )
                for stmt in ordered_statements
            ],
        ),
        sections=list(report.sections),
        period_start=report.period_start,
        period_end=report.period_end,
        freshness_as_of=report.freshness_as_of,
        freshness_note=report.freshness_note,
        quality_note=report.quality_note,
        provenance_state="known" if known else "unknown",
        provenance_unknown_reason=unknown_reason,
        integrity_hash=frozen.integrity_hash if frozen else "",
        provenance=frozen,
    )
