# m4_risk — RULE-007 divergence: revenue up and cash down, or receivables
# growing faster than revenue (FR-5).

from decimal import Decimal

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.errors import RiskDomainError
from app.modules.m4_risk.domain.inputs import RuleInputs, statement_item
from app.modules.m4_risk.domain.outcome import build_finding, statement_source
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT


def _growth(current: Decimal, prior: Decimal) -> Decimal | None:
    """Period-over-period growth, or None when the prior value is zero."""
    if prior == Decimal("0"):
        return None
    return (current - prior) / prior


def evaluate_sales_cash_divergence(inputs: RuleInputs) -> RiskFinding:
    """Fire when revenue rises and operating cash flow falls, or receivables
    grow faster than revenue.

    A direction check over two periods; no threshold. Flat (equal) values
    are neither up nor down. A growth-rate leg with a zero prior value is
    unevaluable — division by zero is never guessed.
    """
    current = inputs.current_statement
    prior = inputs.prior_statement
    revenue_now = statement_item(current, "revenue")
    revenue_prior = statement_item(prior, "revenue")
    cash_now = statement_item(current, "operating_cash_flow")
    cash_prior = statement_item(prior, "operating_cash_flow")
    receivables_now = statement_item(current, "trade_receivables")
    receivables_prior = statement_item(prior, "trade_receivables")
    evidence_inputs = {
        "revenue this period": str(revenue_now) if revenue_now is not None else "not reported",
        "revenue last period": (
            str(revenue_prior) if revenue_prior is not None else "not reported"
        ),
        "operating_cash_flow this period": str(cash_now)
        if cash_now is not None
        else "not reported",
        "operating_cash_flow last period": (
            str(cash_prior) if cash_prior is not None else "not reported"
        ),
        "trade_receivables this period": (
            str(receivables_now) if receivables_now is not None else "not reported"
        ),
        "trade_receivables last period": (
            str(receivables_prior) if receivables_prior is not None else "not reported"
        ),
    }
    source, filing_or_field = statement_source(inputs)
    affected = [prior.period_end, inputs.period_end] if prior is not None else [inputs.period_end]
    missing: list[str] = []
    if current is None:
        missing.append("no current-period statement")
    if prior is None:
        missing.append("no prior-period statement")
    for label, value in (
        ("revenue this period", revenue_now),
        ("revenue last period", revenue_prior),
        ("operating_cash_flow this period", cash_now),
        ("operating_cash_flow last period", cash_prior),
        ("trade_receivables this period", receivables_now),
        ("trade_receivables last period", receivables_prior),
    ):
        if value is None:
            missing.append(f"{label} was not reported")
    if missing:
        return build_finding(
            rule_id="RULE-007",
            name="Divergence - sales up, cash down",
            inputs=inputs,
            triggered=False,
            reason="Insufficient data: " + "; ".join(missing) + ".",
            result="neutral observation: insufficient data",
            affected_periods=affected,
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-007"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if (
        revenue_now is None
        or revenue_prior is None
        or cash_now is None
        or cash_prior is None
        or receivables_now is None
        or receivables_prior is None
    ):
        # Unreachable: every None above was already recorded in `missing`
        # and returned as an insufficient-data finding. The explicit
        # check (not assert) keeps the guarantee under `python -O`.
        raise RiskDomainError("internal_error", 500)
    fired: list[str] = []
    not_judged: list[str] = []
    passed: list[str] = []
    if revenue_now > revenue_prior and cash_now < cash_prior:
        fired.append(
            f"revenue rose from {revenue_prior} to {revenue_now} "
            f"while operating cash flow fell from {cash_prior} to {cash_now}"
        )
    else:
        passed.append(
            f"revenue moved from {revenue_prior} to {revenue_now} "
            f"and operating cash flow moved from {cash_prior} to {cash_now}"
        )
    revenue_growth = _growth(revenue_now, revenue_prior)
    receivables_growth = _growth(receivables_now, receivables_prior)
    # The reason text shows both growth rates, so the Evidence must carry
    # them too — an assistant answer shows no number without its cited
    # backing (M8 invariant; found by the Step 12 evaluation, NFR-3).
    if revenue_growth is not None and receivables_growth is not None:
        evidence_inputs["revenue growth"] = str(revenue_growth)
        evidence_inputs["receivables growth"] = str(receivables_growth)
    if revenue_growth is None or receivables_growth is None:
        not_judged.append(
            "receivables-vs-revenue growth could not be judged (a prior-period value is zero)"
        )
    elif receivables_growth > revenue_growth:
        fired.append(
            f"receivables grew by {receivables_growth} while revenue grew by {revenue_growth}"
        )
    else:
        passed.append(
            f"receivables grew by {receivables_growth}, not faster than revenue at {revenue_growth}"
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
    reason = "; ".join(passed) + "."
    if not_judged:
        reason += " Not judged: " + "; ".join(not_judged) + "."
    return build_finding(
        rule_id="RULE-007",
        name="Divergence - sales up, cash down",
        inputs=inputs,
        triggered=False,
        reason=reason,
        result="neutral observation: rule did not fire",
        affected_periods=affected,
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-007"],
        source=source,
        filing_or_field=filing_or_field,
    )
