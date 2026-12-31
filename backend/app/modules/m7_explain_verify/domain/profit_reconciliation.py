"""Profit-decline reconciliation from reported lines (P08-003..008).

One job: split a change in net income between two periods into the
arithmetic contribution of each reported line — revenue, direct
costs, operating expenses, financing and tax — using only reported
values the caller supplies from verified evidence. A contribution is
arithmetic, not causation: the result labels every line
``arithmetic_contribution`` and keeps management attribution,
association and unsupported causality as separate, explicitly
labelled kinds that this module never manufactures. Missing lines
stay missing: the residual is reported as unexplained instead of
being allocated by guess, and no line is derived from other lines
beyond the stated identity checks.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

AttributionKind = Literal[
    "arithmetic_contribution",
    "management_attribution",
    "association",
    "unsupported_causality",
]

# Reported lines that make up the walk from revenue to net income.
# Sign: revenue-like lines add to profit when they rise; cost-like
# lines subtract when they rise.
_LINES: tuple[tuple[str, str, int], ...] = (
    ("revenue", "Revenue", 1),
    ("cost_of_goods_sold", "Direct costs (cost of goods sold)", -1),
    ("operating_expenses", "Operating expenses", -1),
    ("interest_expense", "Financing (interest expense)", -1),
    ("income_tax_expense", "Tax (income tax expense)", -1),
)

LINE_KEYS: tuple[str, ...] = tuple(key for key, _label, _sign in _LINES) + ("net_income",)


@dataclass(frozen=True)
class Contribution:
    """One line's arithmetic contribution to the profit change."""

    line_key: str
    label: str
    previous: Decimal | None
    current: Decimal | None
    contribution: Decimal | None  # signed effect on net income change
    kind: AttributionKind = "arithmetic_contribution"
    note: str = ""


@dataclass(frozen=True)
class ProfitReconciliation:
    """The walk from previous to current net income, honestly bounded."""

    previous_net_income: Decimal | None
    current_net_income: Decimal | None
    net_income_change: Decimal | None
    contributions: tuple[Contribution, ...]
    explained_change: Decimal
    unexplained_residual: Decimal | None
    complete: bool
    currency: str = ""
    period_label: str = ""

    def summary_lines(self) -> tuple[str, ...]:
        """Plain lines naming each contribution and the residual.

        Wording stays arithmetic ("contributed"), never causal
        ("because management…"), and a missing line says so.
        """
        lines: list[str] = []
        for item in self.contributions:
            if item.contribution is None:
                lines.append(f"{item.label}: not available, so its contribution is not stated.")
            else:
                direction = "added to" if item.contribution >= 0 else "took from"
                lines.append(
                    f"{item.label} {direction} the change in profit by "
                    f"{abs(item.contribution)} (arithmetic contribution)."
                )
        if self.unexplained_residual is not None and self.unexplained_residual != 0:
            lines.append(
                f"Unexplained residual: {self.unexplained_residual}. "
                "Other reported lines and rounding account for the rest; "
                "no cause is claimed for it."
            )
        return tuple(lines)


def reconcile_profit(
    previous: Mapping[str, Decimal | None],
    current: Mapping[str, Decimal | None],
    *,
    currency: str = "",
    period_label: str = "",
) -> ProfitReconciliation:
    """Reconcile net income change from reported line values.

    `previous`/`current` map line keys (see LINE_KEYS) to reported
    values or None when the filing does not report the line. The
    explained change is the sum of computable contributions; the
    residual is whatever of the net income change they do not
    explain, reported as-is.
    """
    contributions: list[Contribution] = []
    explained = Decimal("0")
    complete = True
    for key, label, sign in _LINES:
        before = previous.get(key)
        after = current.get(key)
        if before is None or after is None:
            complete = False
            contributions.append(
                Contribution(key, label, before, after, None, note="reported line missing")
            )
            continue
        contribution = sign * (after - before)
        explained += contribution
        contributions.append(Contribution(key, label, before, after, contribution))
    previous_net = previous.get("net_income")
    current_net = current.get("net_income")
    change = (
        current_net - previous_net if previous_net is not None and current_net is not None else None
    )
    residual = change - explained if change is not None else None
    if change is None:
        complete = False
    return ProfitReconciliation(
        previous_net_income=previous_net,
        current_net_income=current_net,
        net_income_change=change,
        contributions=tuple(contributions),
        explained_change=explained,
        unexplained_residual=residual,
        complete=complete and residual == 0,
        currency=currency,
        period_label=period_label,
    )


def classify_attribution(text: str, *, management_sourced: bool = False) -> AttributionKind:
    """Label a profit explanation sentence by attribution kind (P08-008).

    Arithmetic wording is a contribution; a sentence sourced from
    management commentary is management attribution; "moved with /
    alongside" is association; a bare causal claim with no source is
    unsupported causality and must not be displayed as fact.
    """
    lowered = text.lower()
    if management_sourced or "management said" in lowered or "the company attributed" in lowered:
        return "management_attribution"
    if any(
        phrase in lowered for phrase in ("contributed", "arithmetic", "of the change", "walk from")
    ):
        return "arithmetic_contribution"
    if any(
        phrase in lowered
        for phrase in ("moved with", "alongside", "at the same time", "associated with")
    ):
        return "association"
    return "unsupported_causality"
