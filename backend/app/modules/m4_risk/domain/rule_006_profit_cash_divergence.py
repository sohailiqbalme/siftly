# m4_risk — RULE-006 divergence: net income up, operating cash flow down (FR-5).

from app.contracts.risk import RiskFinding
from app.modules.m4_risk.domain.errors import RiskDomainError
from app.modules.m4_risk.domain.inputs import RuleInputs, statement_flow_blocker, statement_item
from app.modules.m4_risk.domain.outcome import build_finding, statement_source
from app.modules.m4_risk.domain.registry import RULE_TEST_TEXT


def evaluate_profit_cash_divergence(inputs: RuleInputs) -> RiskFinding:
    """Fire when net income rises and operating cash flow falls in the same period.

    A direction check over two periods; no threshold. Flat (equal) values
    are neither up nor down, so they do not fire.
    """
    current = inputs.current_statement
    prior = inputs.prior_statement
    net_income_now = statement_item(current, "net_income")
    net_income_prior = statement_item(prior, "net_income")
    cash_now = statement_item(current, "operating_cash_flow")
    cash_prior = statement_item(prior, "operating_cash_flow")
    evidence_inputs = {
        "net_income this period": (
            str(net_income_now) if net_income_now is not None else "not reported"
        ),
        "net_income last period": (
            str(net_income_prior) if net_income_prior is not None else "not reported"
        ),
        "operating_cash_flow this period": (
            str(cash_now) if cash_now is not None else "not reported"
        ),
        "operating_cash_flow last period": (
            str(cash_prior) if cash_prior is not None else "not reported"
        ),
    }
    source, filing_or_field = statement_source(inputs)
    affected = [prior.period_end, inputs.period_end] if prior is not None else [inputs.period_end]
    blocker = statement_flow_blocker(inputs, "net_income", "operating_cash_flow")
    if blocker is not None:
        return build_finding(
            rule_id="RULE-006",
            name="Divergence - profit up, cash down",
            inputs=inputs,
            triggered=False,
            reason=f"Insufficient data: {blocker}.",
            result="neutral observation: insufficient data",
            affected_periods=affected,
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-006"],
            source=source,
            filing_or_field=filing_or_field,
        )
    missing: list[str] = []
    if current is None:
        missing.append("no current-period statement")
    if prior is None:
        missing.append("no prior-period statement")
    if net_income_now is None:
        missing.append("net_income was not reported for this period")
    if net_income_prior is None:
        missing.append("net_income was not reported for last period")
    if cash_now is None:
        missing.append("operating_cash_flow was not reported for this period")
    if cash_prior is None:
        missing.append("operating_cash_flow was not reported for last period")
    if missing:
        return build_finding(
            rule_id="RULE-006",
            name="Divergence - profit up, cash down",
            inputs=inputs,
            triggered=False,
            reason="Insufficient data: " + "; ".join(missing) + ".",
            result="neutral observation: insufficient data",
            affected_periods=affected,
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-006"],
            source=source,
            filing_or_field=filing_or_field,
        )
    if net_income_now is None or net_income_prior is None or cash_now is None or cash_prior is None:
        # Unreachable: every None above was already recorded in `missing`
        # and returned as an insufficient-data finding. The explicit
        # check (not assert) keeps the guarantee under `python -O`.
        raise RiskDomainError("internal_error", 500)
    income_up = net_income_now > net_income_prior
    cash_down = cash_now < cash_prior
    if income_up and cash_down:
        return build_finding(
            rule_id="RULE-006",
            name="Divergence - profit up, cash down",
            inputs=inputs,
            triggered=True,
            reason=(
                f"Net income rose from {net_income_prior} to {net_income_now} "
                f"while operating cash flow fell from {cash_prior} to {cash_now}."
            ),
            result="risk finding: rule fired",
            affected_periods=affected,
            evidence_inputs=evidence_inputs,
            formula=RULE_TEST_TEXT["RULE-006"],
            source=source,
            filing_or_field=filing_or_field,
        )
    return build_finding(
        rule_id="RULE-006",
        name="Divergence - profit up, cash down",
        inputs=inputs,
        triggered=False,
        reason=(
            f"Net income moved from {net_income_prior} to {net_income_now} "
            f"and operating cash flow moved from {cash_prior} to {cash_now}; "
            "the profit-up and cash-down directions did not both hold."
        ),
        result="neutral observation: rule did not fire",
        affected_periods=affected,
        evidence_inputs=evidence_inputs,
        formula=RULE_TEST_TEXT["RULE-006"],
        source=source,
        filing_or_field=filing_or_field,
    )
