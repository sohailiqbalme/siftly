# m3_analysis — statement duration handling: standalone derivation (AUD-007).
"""A 10-Q cash-flow line is year-to-date cumulative (6m in Q2, 9m in Q3)
while its income lines are one quarter. This module derives the
standalone quarter by subtracting the compatible cumulative predecessor
(Q2 = H1 - Q1, Q3 = 9M - H1) and refuses every incompatible pairing.

Compatibility is strict: same company, same currency, same provider,
same source concept for the line (scope/scale proxy), latest statement
versions only (the caller passes lineage-selected statements), identical
fiscal-year period_start, and a standalone span of one quarter between
the predecessor period_end and this period_end. Balance-sheet
(point-in-time) items are never subtracted. Anything else stays
unresolved and the dependent metric is insufficient_data with the
reason named — a cumulative value is never relabelled quarterly.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from app.contracts.canonical import FinancialStatement, ItemDuration

# Flow (duration) line items: everything except balance-sheet instants.
FLOW_ITEMS = frozenset(
    {
        "revenue",
        "cost_of_goods_sold",
        "gross_profit",
        "operating_income",
        "operating_expenses",
        "net_income",
        "income_tax_expense",
        "pre_tax_income",
        "interest_expense",
        "operating_cash_flow",
        "capital_expenditure",
        "depreciation_and_amortisation",
        "dividends_paid",
        "dividends_per_share",
        "tax_rate",
    }
)
# Items whose cumulative form may be subtracted to a standalone quarter.
# Per-share and rate items are not additive flows and never derive.
DERIVABLE_ITEMS = FLOW_ITEMS - {"dividends_per_share", "tax_rate"}
# Cash-flow-statement lines the pre-RM-06 parser stored on a quarterly
# statement as the longest 60-300 day (year-to-date) fact, while income
# lines were selected at 60-120 days and balance-sheet lines are
# instants. On a legacy quarterly row with no duration metadata these
# four lines are therefore ambiguous (3m, 6m or 9m cannot be proven)
# and must fail closed; legacy annual rows carry period_type as the
# span assertion and legacy quarterly income/instant lines keep the
# span the old selection rule enforced.
LEGACY_AMBIGUOUS_QUARTERLY_ITEMS = frozenset(
    {
        "operating_cash_flow",
        "capital_expenditure",
        "depreciation_and_amortisation",
        "dividends_paid",
    }
)


@dataclass(frozen=True)
class EffectiveStatement:
    """One statement's formula-ready items after duration resolution."""

    statement: FinancialStatement
    items: dict[str, Decimal]
    durations: dict[str, ItemDuration]
    # item -> why its cumulative value could not become standalone
    unresolved: dict[str, str] = field(default_factory=dict)
    # item -> derivation provenance text for Evidence
    derivations: dict[str, str] = field(default_factory=dict)


def _compatible_predecessor(
    current: FinancialStatement,
    item: str,
    duration: ItemDuration,
    candidates: list[FinancialStatement],
) -> FinancialStatement | None:
    """Latest cumulative/quarterly predecessor that may be subtracted, or None."""
    best: FinancialStatement | None = None
    for other in candidates:
        if other.statement_id == current.statement_id:
            continue
        if other.company_id != current.company_id or other.currency != current.currency:
            continue
        if other.provider != current.provider:
            continue
        if item not in other.items:
            continue
        other_duration = other.item_durations.get(item)
        if other_duration is None or other_duration.kind not in ("cumulative", "quarterly"):
            continue
        # Same fiscal year: identical period_start for the line.
        if duration.period_start is None or other_duration.period_start != duration.period_start:
            continue
        # Same reported line/scope: source concept must match when both
        # are recorded (a tag change mid-year breaks subtraction).
        current_source = current.item_sources.get(item)
        other_source = other.item_sources.get(item)
        if current_source and other_source and current_source != other_source:
            continue
        span_days = (current.period_end - other.period_end).days
        if not 60 <= span_days <= 120:
            continue
        if best is None or other.period_end > best.period_end:
            best = other
    return best


def resolve_statement_durations(
    statement: FinancialStatement,
    all_statements: list[FinancialStatement],
) -> EffectiveStatement:
    """Return formula-ready items with cumulative flows derived or withheld.

    Annual and standalone-quarterly flows pass through. A cumulative
    flow on a quarterly statement is derived to the standalone quarter
    when a compatible predecessor exists; otherwise the item is withheld
    from the effective items and recorded in ``unresolved`` so dependent
    metrics fail closed with the duration reason. Legacy quarterly
    cash-flow lines without duration metadata are ambiguous (the
    pre-RM-06 parser stored year-to-date values there) and are withheld
    the same way; an explicitly unknown or period-mismatched flow
    duration is never assumed to match the statement period.
    """
    items: dict[str, Decimal] = {}
    durations: dict[str, ItemDuration] = {}
    unresolved: dict[str, str] = {}
    derivations: dict[str, str] = {}
    for item, value in statement.items.items():
        duration = statement.item_durations.get(item)
        if duration is None:
            # Safe span derivation: the statement's own recorded
            # period bounds are one quarter long. period_start is
            # the earliest winning fact start (parser contract), so
            # no stored line can cover a longer year-to-date span
            # than those bounds; a legacy cash-flow line on such a
            # statement is a standalone quarter. Without recorded
            # bounds, or with bounds longer than a quarter, the
            # value stays ambiguous and fails closed below — a
            # period_end alone never proves a duration.
            if (
                statement.period_type == "quarterly"
                and item in LEGACY_AMBIGUOUS_QUARTERLY_ITEMS
                and statement.period_start is not None
                and 60 <= (statement.period_end - statement.period_start).days <= 120
            ):
                derivation = (
                    "standalone quarter derived from the statement's "
                    f"recorded period bounds {statement.period_start} to "
                    f"{statement.period_end}; no longer span is recorded"
                )
                durations[item] = ItemDuration(
                    kind="quarterly",
                    period_start=statement.period_start,
                    period_end=statement.period_end,
                    duration_days=(statement.period_end - statement.period_start).days,
                    derived=True,
                    derivation=derivation,
                )
                derivations[item] = derivation
                items[item] = value
                continue
            durations[item] = ItemDuration(
                kind="unknown", period_start=None, period_end=statement.period_end
            )
            if statement.period_type == "quarterly" and item in LEGACY_AMBIGUOUS_QUARTERLY_ITEMS:
                unresolved[item] = (
                    f"input '{item}' is a legacy quarterly cash-flow value "
                    "with no recorded duration; whether it covers one "
                    "quarter or a year-to-date span cannot be proven, so "
                    "it is not treated as a standalone quarter"
                )
                continue
            items[item] = value
            continue
        durations[item] = duration
        if item in FLOW_ITEMS and duration.kind == "unknown":
            unresolved[item] = (
                f"input '{item}' has an unknown duration (the source did "
                "not state its period start), so it cannot be assumed "
                f"to cover this {statement.period_type} period"
            )
            continue
        if item in FLOW_ITEMS and duration.kind in ("annual", "quarterly"):
            if duration.kind != statement.period_type:
                unresolved[item] = (
                    f"input '{item}' covers a {duration.kind} span but "
                    f"this is a {statement.period_type} statement; "
                    "incompatible durations are never mixed"
                )
                continue
            items[item] = value
            continue
        if duration.kind != "cumulative" or statement.period_type != "quarterly":
            if duration.kind == "cumulative" and item in FLOW_ITEMS:
                unresolved[item] = (
                    f"input '{item}' is a cumulative year-to-date value on an "
                    f"{statement.period_type} statement and cannot be used as a "
                    "standalone period flow"
                )
                continue
            if item in FLOW_ITEMS and duration.kind == "point_in_time":
                unresolved[item] = (
                    f"input '{item}' is recorded as point-in-time, not a "
                    f"{statement.period_type} flow, so it cannot be used "
                    "as one"
                )
                continue
            items[item] = value
            continue
        if item not in DERIVABLE_ITEMS:
            unresolved[item] = (
                f"input '{item}' is cumulative and is not an additive flow, "
                "so no standalone quarter can be derived"
            )
            continue
        predecessor = _compatible_predecessor(statement, item, duration, all_statements)
        if predecessor is None:
            unresolved[item] = (
                f"input '{item}' is a cumulative year-to-date value "
                f"({duration.period_start} to {duration.period_end}) and no "
                "compatible cumulative predecessor exists to derive the "
                "standalone quarter"
            )
            continue
        derived_value = value - predecessor.items[item]
        derivation = (
            f"standalone quarter derived: cumulative {value} "
            f"({duration.period_start} to {duration.period_end}, "
            f"{statement.filing_reference} v{statement.version}) minus "
            f"cumulative {predecessor.items[item]} "
            f"(to {predecessor.period_end}, {predecessor.filing_reference} "
            f"v{predecessor.version}) = {derived_value}"
        )
        items[item] = derived_value
        derivations[item] = derivation
        durations[item] = ItemDuration(
            kind="quarterly",
            period_start=predecessor.period_end,
            period_end=statement.period_end,
            duration_days=(statement.period_end - predecessor.period_end).days,
            derived=True,
            derivation=derivation,
        )
    return EffectiveStatement(
        statement=statement,
        items=items,
        durations=durations,
        unresolved=unresolved,
        derivations=derivations,
    )


# Flow inputs each metric consumes; a metric whose required flow is an
# unresolved cumulative value is insufficient_data, never mixed-duration.
METRIC_FLOW_INPUTS: dict[str, tuple[str, ...]] = {
    "MET-001": ("revenue",),
    "MET-002": ("net_income",),
    "MET-003": ("gross_profit", "revenue"),
    "MET-004": ("operating_income", "revenue"),
    "MET-005": ("net_income", "revenue"),
    "MET-006": ("net_income",),
    "MET-007": ("net_income",),
    "MET-008": ("operating_income",),
    "MET-009": (),
    "MET-010": (),
    "MET-011": (),
    "MET-012": (),
    "MET-013": ("operating_income", "interest_expense"),
    "MET-014": ("operating_cash_flow",),
    "MET-015": ("operating_cash_flow", "capital_expenditure"),
    "MET-016": ("operating_cash_flow", "capital_expenditure", "revenue"),
    "MET-017": ("revenue",),
    "MET-018": ("cost_of_goods_sold",),
    "MET-019": ("revenue",),
    "MET-020": ("net_income",),
    "MET-021": (),
    "MET-022": ("operating_income", "depreciation_and_amortisation"),
    "MET-023": ("dividends_per_share", "dividends_paid"),
    "MET-024": ("net_income", "operating_cash_flow", "gross_profit", "revenue"),
    "MET-025": ("operating_income", "revenue"),
    "MET-026": ("net_income", "operating_cash_flow"),
}
