# m4_risk — RULE-007 divergence: revenue up and cash down, or receivables
# growing faster than revenue (FR-5).
"""Independent legs (AUD-010): the revenue-vs-cash leg and the
receivables-growth leg are judged separately. A missing receivables
line makes only the second leg insufficient_data; it never suppresses
the first. Missing data is never favourable: if neither leg fires and
a leg could not be judged, the finding is insufficient_data, not a
clean pass. Growth legs need positive prior bases (a zero/negative
prior sign-flips the rate).
"""

from decimal import Decimal

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.inputs import (
    RuleInputs,
    statement_flow_blocker,
    statement_item,
)
from app.modules.m4_risk.domain.outcome import build_finding, statement_source
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT


def _growth(current: Decimal, prior: Decimal) -> Decimal | None:
    """Period-over-period growth, or None when the prior base is not positive."""
    if prior <= Decimal("0"):
        return None
    return (current - prior) / prior


def evaluate_sales_cash_divergence(inputs: RuleInputs) -> RiskFinding:
    """Fire when revenue rises and OCF falls, or receivables outgrow revenue."""
    current = inputs.current_statement
    prior = inputs.prior_statement
    values = {
        "revenue this period": statement_item(current, "revenue"),
        "revenue last period": statement_item(prior, "revenue"),
        "operating_cash_flow this period": statement_item(current, "operating_cash_flow"),
        "operating_cash_flow last period": statement_item(prior, "operating_cash_flow"),
        "trade_receivables this period": statement_item(current, "trade_receivables"),
        "trade_receivables last period": statement_item(prior, "trade_receivables"),
    }
    evidence_inputs = {
        label: str(value) if value is not None else "not reported"
        for label, value in values.items()
    }
    source, filing_or_field = statement_source(inputs)
    affected = [prior.period_end, inputs.period_end] if prior is not None else [inputs.period_end]
    blocker = statement_flow_blocker(inputs, "revenue", "operating_cash_flow", "trade_receivables")
    if blocker is not None:
        return build_finding(
            rule_id="RULE-007",
            name="Divergence - sales up, cash down",
            inputs=inputs,
            triggered=False,
            reason=f"Insufficient data: {blocker}.",
            result="neutral observation: insufficient data",
            affected_periods=affected,
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-007"],
            source=source,
            filing_or_field=filing_or_field,
        )

    fired: list[str] = []
    passed: list[str] = []
    not_judged: list[str] = []

    # Leg 1: revenue up, operating cash flow down.
    revenue_now = values["revenue this period"]
    revenue_prior = values["revenue last period"]
    cash_now = values["operating_cash_flow this period"]
    cash_prior = values["operating_cash_flow last period"]
    if revenue_now is None or revenue_prior is None or cash_now is None or cash_prior is None:
        missing = [
            label
            for label in (
                "revenue this period",
                "revenue last period",
                "operating_cash_flow this period",
                "operating_cash_flow last period",
            )
            if values[label] is None
        ]
        not_judged.append(
            "revenue-vs-cash leg could not be judged (" + ", ".join(missing) + " not reported)"
        )
    elif revenue_now > revenue_prior and cash_now < cash_prior:
        fired.append(
            f"revenue rose from {revenue_prior} to {revenue_now} "
            f"while operating cash flow fell from {cash_prior} to {cash_now}"
        )
    else:
        passed.append(
            f"revenue moved from {revenue_prior} to {revenue_now} "
            f"and operating cash flow moved from {cash_prior} to {cash_now}"
        )

    # Leg 2: receivables growth vs revenue growth (independent).
    receivables_now = values["trade_receivables this period"]
    receivables_prior = values["trade_receivables last period"]
    if (
        receivables_now is None
        or receivables_prior is None
        or revenue_now is None
        or revenue_prior is None
    ):
        missing = [
            label
            for label in (
                "trade_receivables this period",
                "trade_receivables last period",
                "revenue this period",
                "revenue last period",
            )
            if values[label] is None
        ]
        not_judged.append(
            "receivables-growth leg could not be judged (" + ", ".join(missing) + " not reported)"
        )
    else:
        revenue_growth = _growth(revenue_now, revenue_prior)
        receivables_growth = _growth(receivables_now, receivables_prior)
        if revenue_growth is not None and receivables_growth is not None:
            evidence_inputs["revenue growth"] = str(revenue_growth)
            evidence_inputs["receivables growth"] = str(receivables_growth)
        if revenue_growth is None or receivables_growth is None:
            not_judged.append(
                "receivables-vs-revenue growth could not be judged "
                "(a prior-period value is zero or negative)"
            )
        elif receivables_growth > revenue_growth:
            fired.append(
                f"receivables grew by {receivables_growth} while revenue grew by {revenue_growth}"
            )
        else:
            passed.append(
                f"receivables grew by {receivables_growth}, not faster "
                f"than revenue at {revenue_growth}"
            )

    if fired:
        reason = "; ".join(fired) + "."
        if not_judged:
            reason += " Not judged: " + "; ".join(not_judged) + "."
        return build_finding(
            rule_id="RULE-007",
            name="Divergence - sales up, cash down",
            inputs=inputs,
            triggered=True,
            reason=reason,
            result="risk finding: rule fired",
            affected_periods=affected,
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-007"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if not_judged:
        reason = "Insufficient data: " + "; ".join(not_judged) + "."
        if passed:
            reason += " Judged leg: " + "; ".join(passed) + "."
        return build_finding(
            rule_id="RULE-007",
            name="Divergence - sales up, cash down",
            inputs=inputs,
            triggered=False,
            reason=reason,
            result="neutral observation: insufficient data",
            affected_periods=affected,
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-007"],
            source=source,
            filing_or_field=filing_or_field,
        )
    return build_finding(
        rule_id="RULE-007",
        name="Divergence - sales up, cash down",
        inputs=inputs,
        triggered=False,
        reason="; ".join(passed) + ".",
        result="neutral observation: rule did not fire",
        affected_periods=affected,
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-007"],
        source=source,
        filing_or_field=filing_or_field,
    )
