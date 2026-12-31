# m3_analysis — build MetricResult + Evidence records from a formula outcome.

from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal

from app.contracts.canonical import FinancialStatement
from app.contracts.evidence import Evidence, OutputLabel
from app.contracts.metrics import MetricResult, MetricStatus
from app.core.decimal_precision import quantize_decimal
from app.modules.m3_analysis.domain.inputs import PRICE_METRIC_IDS, PricedClose
from app.modules.m3_analysis.domain.registry import MetricDefinition, formula_version

# Formula version lives in config/metrics.yaml (AUD-029); this name is
# kept for existing importers. Builders call formula_version() so a
# config bump is stamped on new results while old snapshots keep theirs.
FORMULA_VERSION = formula_version()


def _result_unit(definition: MetricDefinition, statement: FinancialStatement) -> str:
    """Unit for a result; "currency" metrics take the statement's currency."""
    if definition.unit == "currency":
        return statement.currency.strip().upper()
    return definition.unit


def _evidence_inputs(
    metric_id: str,
    current: Mapping[str, Decimal],
    prior: Mapping[str, Decimal] | None,
    share_price: Decimal | None,
    current_sources: Mapping[str, str] | None = None,
    prior_sources: Mapping[str, str] | None = None,
    extra_inputs: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Stringify every available input so the evidence record is complete.

    A priced close also records its provenance (provider, trade date,
    currency, adjustment basis, retrieval time) so a price metric's
    evidence shows exactly which bar fed the formula. The raw close
    itself is never recorded (D99: free-tier licences are non-display):
    the ``share_price`` input carries the non-numeric marker
    ``"withheld"`` so the formula trace stays readable, the value can
    never be returned or displayed, and no raw-close token can enter
    the M7 verifier's linked-token set through the evidence inputs.
    The marker deliberately contains no digits, so it links nothing.
    """
    inputs: dict[str, str] = {f"current.{key}": str(value) for key, value in current.items()}
    # Disclose the exact source concept each reported line came from, so an
    # alternate same-line XBRL tag is visible in the trace, never hidden.
    # Legacy statements with no recorded provenance add nothing (unknown).
    for key, source in (current_sources or {}).items():
        if key in current:
            inputs[f"current.{key}_source"] = source
    if prior is not None:
        inputs.update({f"prior.{key}": str(value) for key, value in prior.items()})
        for key, source in (prior_sources or {}).items():
            if key in prior:
                inputs[f"prior.{key}_source"] = source
    if extra_inputs:
        inputs.update(extra_inputs)
    # AUD-048g: the withheld marker + provenance belong only to metrics
    # whose formula consumes the price; stamping them on every metric
    # implied a price input that was never used.
    if share_price is not None and metric_id in PRICE_METRIC_IDS:
        inputs["share_price"] = "withheld"
        provenance = share_price.provenance if isinstance(share_price, PricedClose) else None
        if provenance is not None:
            inputs["share_price_provider"] = provenance.provider
            inputs["share_price_trade_date"] = provenance.trade_date.isoformat()
            inputs["share_price_currency"] = provenance.currency
            inputs["share_price_adjustment"] = provenance.adjustment or "unknown"
            if provenance.retrieved_at is not None:
                inputs["share_price_retrieved_at"] = provenance.retrieved_at.isoformat()
            if provenance.exchange_mic is not None:
                inputs["share_price_exchange_mic"] = provenance.exchange_mic
            if provenance.market_code is not None:
                inputs["share_price_market_code"] = provenance.market_code
    return inputs


def _price_incompatibility(
    definition: MetricDefinition,
    statement: FinancialStatement,
    share_price: Decimal | None,
) -> str | None:
    """Reason a priced close must not feed this metric, or None when usable.

    Only price-consuming metrics are gated: the bar currency must match
    the statement currency and the trade date must not be after the
    statement period end. (Freshness window + provider precedence are
    enforced when the close is resolved in inputs.py.)
    """
    if definition.metric_id not in PRICE_METRIC_IDS:
        return None
    if not isinstance(share_price, PricedClose):
        return None
    provenance = share_price.provenance
    if provenance.currency != statement.currency.strip().upper():
        return (
            f"share price currency {provenance.currency} does not match statement "
            f"currency {statement.currency} for {definition.metric_id}"
        )
    if provenance.trade_date > statement.period_end:
        return (
            f"share price trade date {provenance.trade_date.isoformat()} is after "
            f"period end {statement.period_end.isoformat()} for {definition.metric_id}"
        )
    return None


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
        version=formula_version(),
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
    current_sources: Mapping[str, str] | None = None,
    prior_sources: Mapping[str, str] | None = None,
    extra_inputs: Mapping[str, str] | None = None,
) -> MetricResult:
    """Build a computed MetricResult with its Evidence record.

    A price metric whose close is currency-incompatible with the statement
    fails closed to insufficient_data instead of showing a mixed-currency
    figure.
    """
    incompatibility = _price_incompatibility(definition, statement, share_price)
    if incompatibility is not None:
        return build_unavailable_result(
            definition,
            statement,
            "insufficient_data",
            incompatibility,
            current,
            prior,
            share_price,
            current_sources,
            prior_sources,
            extra_inputs,
        )
    output_label: OutputLabel = (
        "provider_retrieved" if definition.metric_id == "MET-014" else "system_calculated"
    )
    # Documented storage precision (AUD-025): quantize once, before the
    # result and Evidence are built, so value == evidence result ==
    # stored Numeric(38,12) figure. No database-side silent rounding.
    value = quantize_decimal(value)
    return MetricResult(
        metric_id=definition.metric_id,
        name=definition.name,
        company_id=statement.company_id,
        period_end=statement.period_end,
        status="computed",
        value=value,
        unit=_result_unit(definition, statement),
        period_type=statement.period_type,
        duration_kind="annual" if statement.period_type == "annual" else "quarterly",
        version=formula_version(),
        evidence=_build_evidence(
            definition,
            statement,
            str(value),
            _evidence_inputs(
                definition.metric_id,
                current,
                prior,
                share_price,
                current_sources,
                prior_sources,
                extra_inputs,
            ),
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
    current_sources: Mapping[str, str] | None = None,
    prior_sources: Mapping[str, str] | None = None,
    extra_inputs: Mapping[str, str] | None = None,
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
        unit=_result_unit(definition, statement),
        period_type=statement.period_type,
        duration_kind="annual" if statement.period_type == "annual" else "quarterly",
        version=formula_version(),
        evidence=_build_evidence(
            definition,
            statement,
            status,
            _evidence_inputs(
                definition.metric_id,
                current,
                prior,
                share_price,
                current_sources,
                prior_sources,
                extra_inputs,
            ),
            output_label="system_calculated",
        ),
    )
