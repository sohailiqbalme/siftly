"""Statement restatement lineage and point-in-time selection (RM-04).

One job: decide, from versioned statement rows, which version of each
reporting period was knowable at a cutoff. A lineage is one
(company, filing family, period_type, period_end, provider) — an
original filing, its restatements and its amendment (10-K/A, 10-Q/A)
are versions of the same lineage, while annual vs quarterly and 8-K
lineages never supersede each other.

Selection never leaks the future: with a cutoff, only versions filed at
or before the cutoff are eligible, and the winner is the latest filed
(version breaks same-day ties). Without a cutoff the latest filed
version wins. Superseded versions stay stored and readable through the
unfiltered list; snapshots keep the evidence they were built from.
"""

from collections.abc import Iterable
from datetime import date, datetime

from app.contracts.canonical import FinancialStatement, filing_family

LineageKey = tuple[str, str, str, date, str]


def statement_lineage_key(statement: FinancialStatement) -> LineageKey:
    """Identity of the reporting period a statement version belongs to."""
    return (
        statement.company_id,
        filing_family(statement.filing_type),
        statement.period_type,
        statement.period_end,
        statement.provider,
    )


def select_latest_statement_versions(
    statements: Iterable[FinancialStatement],
    *,
    cutoff: datetime | None = None,
) -> list[FinancialStatement]:
    """Latest knowable version per lineage, oldest period first.

    ``cutoff`` is an inclusive filing-time bound: a restatement filed
    after the cutoff is invisible, so a historical analysis rebuilt as
    of that moment cannot leak later corrections.
    """
    winners: dict[LineageKey, FinancialStatement] = {}
    for statement in statements:
        if cutoff is not None and statement.filed_at > cutoff:
            continue
        key = statement_lineage_key(statement)
        existing = winners.get(key)
        if existing is None or (
            statement.filed_at,
            statement.version,
            statement.statement_id,
        ) >= (existing.filed_at, existing.version, existing.statement_id):
            winners[key] = statement
    return sorted(
        winners.values(),
        key=lambda stmt: (stmt.period_end, stmt.period_type, stmt.filing_type),
    )
