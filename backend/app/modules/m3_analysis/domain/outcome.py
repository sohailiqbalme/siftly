# m3_analysis — build MetricResult + Evidence records from a formula outcome.

from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal

from app.contracts.canonical import FinancialStatement
from app.contracts.evidence import Evidence, OutputLabel
from app.contracts.metrics import MetricResult, MetricStatus
from app.modules.m3_analysis.domain.registry import MetricDefinition

FORMULA_VERSION = "1.0.0"


def _evidence_inputs(
    current: Mapping[str, Decimal],
    prior: Mapping[str, Decimal] | None,
    share_price: Decimal | None,
) -> dict[str, str]:
    """Stringify every available input so the evidence record is complete."""
    inputs: dict[str, str] = {f"current.{key}": str(value) for key, value in current.items()}
    if prior is not None:
        inputs.update({f"prior.{key}": str(value) for key, value in prior.items()})
    if share_price is not None:
        inputs["share_price"] = str(share_price)
    return inputs


def _build_evidence(
    definition: MetricDefinition,
    statement: FinancialStatement,
    result: str,
    inputs: dict[str, str],
    *,
    output_label: OutputLabel,
) -> Evidence:
    """Build the provenance record for one metric result (FR-9)."""
    return Evidence(
        source=statement.provider,
        filing_or_field=statement.filing_reference,
        formula=definition.formula,
        inputs=inputs,
        timestamp=datetime.now(UTC),
        version=FORMULA_VERSION,
        result=result,
        output_label=output_label,
    )


def build_computed_result(
    definition: MetricDefinition,
    statement: FinancialStatement,
    value: Decimal,
    current: Mapping[str, Decimal],
    prior: Mapping[str, Decimal] | None,
    share_price: Decimal | None,
) -> MetricResult:
    """Build a computed MetricResult with its Evidence record."""
    output_label: OutputLabel = (
        "provider_retrieved" if definition.metric_id == "MET-014" else "system_calculated"
    )
    return MetricResult(
        metric_id=definition.metric_id,
        name=definition.name,
        company_id=statement.company_id,
        period_end=statement.period_end,
        status="computed",
        value=value,
        unit=definition.unit,
        version=FORMULA_VERSION,
        evidence=_build_evidence(
            definition,
            statement,
            str(value),
            _evidence_inputs(current, prior, share_price),
            output_label=output_label,
        ),
    )


def build_unavailable_result(
    definition: MetricDefinition,
    statement: FinancialStatement,
    status: MetricStatus,
    reason: str,
    current: Mapping[str, Decimal],
    prior: Mapping[str, Decimal] | None,
    share_price: Decimal | None,
) -> MetricResult:
    """Build a fail-closed MetricResult: value None, reason required, evidence kept."""
    return MetricResult(
        metric_id=definition.metric_id,
        name=definition.name,
        company_id=statement.company_id,
        period_end=statement.period_end,
        status=status,
        value=None,
        reason=reason,
        unit=definition.unit,
        version=FORMULA_VERSION,
        evidence=_build_evidence(
            definition,
            statement,
            status,
            _evidence_inputs(current, prior, share_price),
            output_label="system_calculated",
        ),
    )
