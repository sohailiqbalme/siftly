# m6_evidence — freeze typed provenance into a report snapshot (RM-08).

"""Build the `FrozenProvenance` graph at report assembly time.

Everything an export later needs is copied here, once: all statement
periods (current, prior, prior2 and earlier), filed/acceptance/retrieval
dates, the statement list with its supersession chain, sources, locators
(accession + XBRL concept per reported line), observations (original and
normalized values), transformations, calculations with substituted
inputs, claims bound to calculations, formula versions and citations.
After this freeze, export reads the snapshot only — zero live join
(AUD-023). When no statements are available the provenance is explicit
unknown with a reason; it is never backfilled from live rows later.
"""

from collections.abc import Sequence

from app.contracts.canonical import Company, FinancialStatement
from app.contracts.metrics import MetricResult
from app.contracts.provenance import (
    Calculation,
    Claim,
    FrozenCompany,
    FrozenProvenance,
    FrozenStatement,
    Locator,
    Observation,
    SourceEntity,
    Transformation,
    compute_integrity_hash,
    seal_provenance,
    unknown_provenance,
)
from app.contracts.risk import RiskFinding
from app.core.evidence_links import resolve_source_link
from app.modules.m6_evidence.domain.figure_ids import finding_figure_id, metric_figure_id


def _frozen_company(company: Company | None, company_id: str) -> FrozenCompany:
    if company is None:
        return FrozenCompany(
            company_id=company_id,
            provenance_state="unknown",
            unknown_reason="company identity was not available when the snapshot was assembled",
        )
    return FrozenCompany(
        company_id=company.company_id,
        name=company.name,
        sector=company.sector,
        market_code=company.market_code,
        provenance_state="known",
    )


def freeze_provenance(
    *,
    company_id: str,
    company: Company | None,
    statements: Sequence[FinancialStatement],
    metrics: Sequence[MetricResult],
    findings: Sequence[RiskFinding],
) -> FrozenProvenance:
    """Freeze the full typed provenance graph for one snapshot."""
    frozen_company = _frozen_company(company, company_id)
    if not statements:
        return unknown_provenance(
            "no validated statements were available when the snapshot was assembled; "
            "provenance is explicitly unknown and must not be backfilled from live rows",
            company=frozen_company,
        )
    ordered = sorted(statements, key=lambda s: (s.period_end, s.filed_at, s.statement_id))
    jurisdiction = company.market_code if company else "unknown"
    sources: list[SourceEntity] = []
    locators: list[Locator] = []
    observations: list[Observation] = []
    frozen_statements: list[FrozenStatement] = []
    # Supersession: within one lineage the provider's version chain is
    # preserved verbatim; a restatement never overwrites its predecessor.
    source_by_statement: dict[str, str] = {}
    for stmt in ordered:
        source_id = f"source:{stmt.statement_id}"
        source_by_statement[stmt.statement_id] = source_id
        supersedes_source = (
            f"source:{stmt.supersedes_statement_id}" if stmt.supersedes_statement_id else None
        )
        source_url, link_status, link_reason = resolve_source_link(
            provider=stmt.provider,
            filing_reference=stmt.filing_reference,
            issuer_id=(company.external_ids.get("sec_cik", "") if company else ""),
        )
        source = SourceEntity(
            source_id=source_id,
            publisher=stmt.provider,
            title=f"{stmt.filing_type} {stmt.period_end.isoformat()}",
            document_id=stmt.filing_reference,
            canonical_url=source_url,
            link_status=link_status,
            link_reason=link_reason,
            published_at=stmt.acceptance_at or stmt.filed_at,
            retrieved_at=stmt.retrieved_at,
            license="unknown",
            display_rights="unknown",
            version=stmt.version,
            supersedes_source_id=supersedes_source,
        )
        sources.append(source.model_copy(update={"integrity_hash": compute_integrity_hash(source)}))
        frozen_statements.append(
            FrozenStatement(
                statement_id=stmt.statement_id,
                company_id=stmt.company_id,
                filing_type=stmt.filing_type,
                filing_reference=stmt.filing_reference,
                period_start=stmt.period_start,
                period_end=stmt.period_end,
                period_type=stmt.period_type,
                filed_at=stmt.filed_at,
                acceptance_at=stmt.acceptance_at,
                retrieved_at=stmt.retrieved_at,
                provider=stmt.provider,
                jurisdiction=jurisdiction,
                currency=stmt.currency,
                version=stmt.version,
                supersedes_statement_id=stmt.supersedes_statement_id,
                source_id=source_id,
                source_url=source_url,
                link_status=link_status,
                link_reason=link_reason,
                item_sources=dict(stmt.item_sources),
            )
        )
        for name in sorted(stmt.items):
            concept = stmt.item_sources.get(name, "")
            locator_id = f"locator:{stmt.statement_id}:{name}"
            locators.append(
                Locator(
                    locator_id=locator_id,
                    source_id=source_id,
                    provenance_state="known" if concept else "unknown",
                    unknown_reason=(
                        "" if concept else "source concept was not recorded for this line"
                    ),
                    xbrl_concept=concept,
                    accession_number=stmt.filing_reference,
                    observation_date=stmt.period_end,
                )
            )
            value = str(stmt.items[name])
            observations.append(
                Observation(
                    observation_id=f"observation:{stmt.statement_id}:{name}",
                    company_id=stmt.company_id,
                    jurisdiction=jurisdiction,
                    currency=stmt.currency,
                    scale="unknown",
                    original_value=value,
                    normalized_value=value,
                    precision="unknown",
                    unit=stmt.currency,
                    validation_state="valid",
                    fact_kind="provider_fact",
                    source_id=source_id,
                    locator_id=locator_id,
                    period_start=stmt.period_start,
                    period_end=stmt.period_end,
                    version=stmt.version,
                    supersedes_observation_id=(
                        f"observation:{stmt.supersedes_statement_id}:{name}"
                        if stmt.supersedes_statement_id
                        else None
                    ),
                )
            )
    transformations: list[Transformation] = []
    calculations: list[Calculation] = []
    claims: list[Claim] = []
    formula_versions: dict[str, str] = {}
    citations: list[str] = []
    observation_ids = {o.observation_id for o in observations}
    for row in metrics:
        figure_id = metric_figure_id(row.metric_id, row.period_end)
        formula_versions[row.metric_id] = row.version
        transformation_id = f"transformation:{figure_id}"
        transformations.append(
            Transformation(
                transformation_id=transformation_id,
                kind="formula_application",
                description=f"{row.name}: {row.evidence.formula}",
                formula_id=row.metric_id,
                formula_version=row.version,
                output_ref=f"calculation:{figure_id}",
            )
        )
        calculations.append(
            Calculation(
                calculation_id=f"calculation:{figure_id}",
                formula_id=row.metric_id,
                formula_version=row.version,
                expression=row.evidence.formula,
                substituted_inputs=dict(row.evidence.inputs),
                result=str(row.value) if row.value is not None else "",
                unit=row.unit,
                fact_kind="derived",
                transformation_ids=[transformation_id],
            )
        )
        claims.append(
            Claim(
                claim_id=f"claim:{figure_id}",
                text=f"{row.name} ({row.period_end.isoformat()})",
                fact_kind="derived",
                calculation_id=f"calculation:{figure_id}",
                source_ids=sorted(
                    {
                        source_by_statement[s.statement_id]
                        for s in ordered
                        if s.filing_reference == row.evidence.filing_or_field
                    }
                ),
            )
        )
        citations.append(
            f"{row.metric_id}@{row.version} {row.evidence.source} "
            f"{row.evidence.filing_or_field} {row.period_end.isoformat()}"
        )
    for finding in findings:
        figure_id = finding_figure_id(finding.rule_id)
        formula_versions[finding.rule_id] = finding.threshold_version
        transformations.append(
            Transformation(
                transformation_id=f"transformation:{figure_id}",
                kind="project_rule_evaluation",
                description=f"{finding.name}: {finding.evidence.formula}",
                formula_id=finding.rule_id,
                formula_version=finding.threshold_version,
                output_ref=f"calculation:{figure_id}",
            )
        )
        calculations.append(
            Calculation(
                calculation_id=f"calculation:{figure_id}",
                formula_id=finding.rule_id,
                formula_version=finding.threshold_version,
                expression=finding.evidence.formula,
                substituted_inputs=dict(finding.evidence.inputs),
                result=finding.label,
                fact_kind="project_rule",
                transformation_ids=[f"transformation:{figure_id}"],
            )
        )
        claims.append(
            Claim(
                claim_id=f"claim:{figure_id}",
                text=finding.name,
                fact_kind="project_rule",
                calculation_id=f"calculation:{figure_id}",
            )
        )
        citations.append(
            f"{finding.rule_id}@{finding.threshold_version} {finding.evidence.source} "
            f"{finding.evidence.filing_or_field} {finding.period_end.isoformat()}"
        )
    del observation_ids  # observations bind via locator/source graph above
    return seal_provenance(
        FrozenProvenance(
            provenance_state="known",
            company=frozen_company,
            statements=frozen_statements,
            sources=sources,
            locators=locators,
            observations=observations,
            transformations=transformations,
            calculations=calculations,
            claims=claims,
            formula_versions=formula_versions,
            citations=sorted(set(citations)),
        )
    )
