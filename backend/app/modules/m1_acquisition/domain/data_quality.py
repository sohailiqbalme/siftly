"""Data-quality evaluation for M1 ingestion (FR-3)."""

from datetime import UTC, date, datetime

from app.contracts.canonical import (
    Company,
    DataQualityReport,
    FinancialStatement,
    PriceBar,
    QualityFlag,
)

CORE_STATEMENT_INPUTS = (
    "revenue",
    "net_income",
    "total_assets",
    "shareholders_equity",
    "operating_cash_flow",
)
# Single home for the shared M1/M2 constants: M2 imports these via
# app.modules.m1_acquisition.api (never the reverse direction). The 400-day
# threshold stays a shared code constant until the supervisor rules on config.
DEFAULT_STALE_ANNUAL_DAYS = 400


def evaluate_ingestion_quality(
    *,
    company: Company,
    statements: list[FinancialStatement],
    price_bars: list[PriceBar],
    parser_flags: list[QualityFlag] | None = None,
    reference_date: date | None = None,
    stale_annual_days: int = DEFAULT_STALE_ANNUAL_DAYS,
) -> DataQualityReport:
    """Inspect ingested statements & prices for missing, stale, or inconsistent inputs (FR-3)."""
    ref_date = reference_date if reference_date is not None else datetime.now(UTC).date()
    flags: list[QualityFlag] = list(parser_flags or [])
    missing_inputs: list[str] = []
    stale_inputs: list[str] = []

    if not statements:
        flags.append(
            QualityFlag(
                code="MISSING_STATEMENTS",
                severity="error",
                field="financial_statements",
                reason="No 10-K, 10-Q, or 8-K filings were retrieved for this company.",
            )
        )
        missing_inputs.append("financial_statements")

    if not price_bars:
        flags.append(
            QualityFlag(
                code="MISSING_PRICE_DATA",
                severity="warning",
                field="price_bars",
                reason="No price bars available from the current MarketDataSource adapter.",
            )
        )
        missing_inputs.append("price_bars")

    periodic = [s for s in statements if s.filing_type in ("10-K", "10-Q")]
    if periodic:
        latest = max(periodic, key=lambda s: s.period_end)
        for field_name in CORE_STATEMENT_INPUTS:
            if field_name not in latest.items:
                missing_inputs.append(field_name)
                flags.append(
                    QualityFlag(
                        code="MISSING_STATEMENT_INPUT",
                        severity="warning",
                        field=field_name,
                        reason=(
                            f"Missing '{field_name}' on latest "
                            f"{latest.filing_type} ({latest.period_end})."
                        ),
                    )
                )

        if (ref_date - latest.period_end).days > stale_annual_days:
            stale_label = f"{latest.filing_type}:{latest.period_end.isoformat()}"
            stale_inputs.append(stale_label)
            flags.append(
                QualityFlag(
                    code="STALE_FILING",
                    severity="warning",
                    field="period_end",
                    reason=(
                        f"Latest statement period {latest.period_end} is older than "
                        f"{stale_annual_days} days."
                    ),
                )
            )

    for stmt in statements:
        if stmt.period_end > ref_date:
            flags.append(
                QualityFlag(
                    code="FUTURE_PERIOD_DATE",
                    severity="error",
                    field="period_end",
                    reason=f"Statement period_end {stmt.period_end} is in the future.",
                )
            )
        if stmt.filing_type == "10-K" and stmt.period_end.month != company.fiscal_year_end_month:
            flags.append(
                QualityFlag(
                    code="FISCAL_YEAR_END_MISMATCH",
                    severity="warning",
                    field="period_end",
                    reason=(
                        f"Annual filing period_end month {stmt.period_end.month} differs from "
                        f"company fiscal_year_end_month {company.fiscal_year_end_month}."
                    ),
                )
            )

    passed = not any(flag.severity == "error" for flag in flags)
    return DataQualityReport(
        company_id=company.company_id,
        passed=passed,
        flags=flags,
        missing_inputs=sorted(set(missing_inputs)),
        stale_inputs=sorted(set(stale_inputs)),
    )
