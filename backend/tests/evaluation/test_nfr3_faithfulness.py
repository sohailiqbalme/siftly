# m10_evaluation — NFR-3 AI faithfulness measurement (R-03).
#
# Leg 1: the fixed 50-question set through the real assistant
# (`ask_question`, fake adapter), every displayed figure in every
# answer checked against the answer's own cited evidence — exact at
# stored NUMERIC(20,6) precision, or exactly a canonical plain form
# of the evidence value in its unit/currency/metric context (67.8%,
# ≈ $19.3 billion, 1.22x, 8 of 9), with the sign kept (a negative
# value must match its evidence, not its unsigned part). The context
# for each cited record is recovered from the saved metric/comparison
# it came from, so a figure dressed in the wrong family or currency
# counts as unbacked here too.
# Leg 2: deliberately wrong figures planted in drafts, fed to the M7
# verifier — the catch rate. Leg 3 (open-LLM comparison) is BLOCKED and
# covered by its own protocol test in T018, not here.
#
# The fake adapter is deterministic, so legs 1–2 measure the verifier
# and the draft builders, not a model. The report says so plainly.

import re
from decimal import Decimal

import pytest

from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.core.plain_format import DisplayContext
from app.modules.m7_explain_verify.api import verify_statements
from app.modules.m7_explain_verify.domain.number_match import (
    displayed_form_traces,
    values_match_at_stored_precision,
)
from app.modules.m7_explain_verify.domain.text_guard import displayed_number_spans
from app.modules.m8_assistant.api import ask_question
from app.modules.m8_assistant.domain.classifier import classify_question
from tests.evaluation.evaluation_env import EvaluationEnv
from tests.evaluation.question_set import QUESTIONS
from tests.evaluation.wrong_figure_probes import CONTROLS, PROBES

pytestmark = [pytest.mark.evaluation, pytest.mark.integration]

# A decimal number in answer text, keeping a leading minus sign.
# m-T20: the token must not sit next to a letter, dash, digit or dot, so
# digit fragments inside identifiers ("RULE-001"), dates ("2024-09-30")
# and versions ("1.0.0") are never counted as numbers. A trailing full
# stop at a sentence end is still allowed (it is not followed by a digit).
_DECIMAL_TOKEN = re.compile(r"(?<![A-Za-z0-9.-])-?\d+\.\d+(?![A-Za-z0-9-])(?!\.\d)")

# The NFR-3 bars, written in the test (SRS §5, provisional).
LEG1_MIN_MATCH_RATE = Decimal("0.95")
LEG2_MIN_CATCH_RATE = Decimal("0.90")


def _number_is_backed(
    span: str,
    answer_evidence: list[Evidence],
    context_pairs: list[tuple[Evidence, DisplayContext]],
) -> bool:
    """One displayed figure is backed by a cited result, formula or input.

    Backed means the span traces to a cited result (exact, or exactly
    a canonical plain form in that record's own unit/currency/metric
    context, recovered from the saved metric/comparison the record
    came from), or its bare token is quoted from a cited formula or
    matches a cited input value at stored precision.
    """
    token = span.lstrip("≈ ").lstrip("+-$€£").split()[0].rstrip("%×")

    def _key(record: Evidence) -> tuple[str, str, tuple[tuple[str, str], ...]]:
        # A peer comparison computed during the ask carries a fresh
        # timestamp, so records match on result + formula + inputs —
        # the figure and its provenance inputs, not the clock.
        return (record.result, record.formula, tuple(sorted(record.inputs.items())))

    cited_keys = {_key(record) for record in answer_evidence}
    if any(
        _key(record) in cited_keys and displayed_form_traces(span, record.result, context)
        for record, context in context_pairs
    ):
        return True
    return any(
        token in record.formula
        or any(
            values_match_at_stored_precision(token, value) or token in value
            for value in record.inputs.values()
        )
        for record in answer_evidence
    )


def _tamper_value(value: str, tamper: str) -> str:
    """Change a stored value the way the probe says (never back to the same value)."""
    number = Decimal(value)
    if tamper == "plus_one":
        return str(number + 1)
    if tamper == "sign_flip":
        return str(-number)
    if tamper == "scale_ten":
        return str(number * 10)
    if tamper == "digit_change":
        changed = list(value)
        for index, char in enumerate(changed):
            if char.isdigit():
                changed[index] = "9" if char != "9" else "8"
                break
        tampered = "".join(changed)
        assert tampered != value
        return tampered
    raise ValueError(f"unknown tamper: {tamper}")


def test_nfr3_leg1_numbers_in_answers_match_the_saved_evidence(
    eval_env: EvaluationEnv,
) -> None:
    """NFR-3 leg 1: >=95% of the numbers in the 50 answers match the evidence."""
    total_numbers = 0
    backed_numbers = 0
    unbacked: list[tuple[str, str]] = []
    with eval_env.session_factory() as db:
        # Recover each saved figure's unit/metric context, so a span
        # counts as backed only in its own family/currency. Metric
        # records pair directly; peer median/range records pair through
        # the same comparison + draft builder the assistant uses, with
        # the same peer set the question asks about.
        from app.modules.m3_analysis.api import list_latest_metrics
        from app.modules.m5_peers.api import compare_peers, suggest_peers
        from app.modules.m8_assistant.domain import draft_builder

        context_pairs: list[tuple[Evidence, DisplayContext]] = []
        latest_by_company: dict[str, dict[str, object]] = {}
        for ticker in ("aapl", "msft", "nvda", "googl", "jnj", "jpm"):
            company_id = eval_env.company_id(ticker)
            results = list_latest_metrics(db, company_id)
            context_pairs.extend(
                (
                    result.evidence,
                    DisplayContext(metric_id=result.metric_id, unit=result.unit),
                )
                for result in results
            )
            latest: dict[str, object] = {}
            for result in results:
                current = latest.get(result.metric_id)
                if current is None or result.period_end > current.period_end:  # type: ignore[attr-defined]
                    latest[result.metric_id] = result
            latest_by_company[company_id] = latest

        for question in QUESTIONS:
            answer = ask_question(
                db,
                eval_env.user,
                eval_env.company_id(question.ticker),
                question.question,
                peer_company_ids=[eval_env.company_id(t) for t in question.peer_tickers] or None,
            )
            if question.intent == "scope_declined":
                assert answer.answer.mode == "scope_declined", question.qid
                continue
            assert answer.answer.mode == "deterministic_fallback", question.qid
            assert classify_question(question.question).intent == question.intent, question.qid
            if question.intent == "comparison":
                company_id = eval_env.company_id(question.ticker)
                peer_ids = [eval_env.company_id(t) for t in question.peer_tickers] or [
                    peer.company_id for peer in suggest_peers(db, company_id)[:3]
                ]
                comparison = compare_peers(db, company_id, peer_ids)
                peer_draft = draft_builder.draft_for_comparison(
                    "en",
                    list(comparison.comparisons),
                    latest_by_company[company_id],  # type: ignore[arg-type]
                )
                context_pairs.extend(zip(peer_draft.evidence, peer_draft.contexts, strict=True))
            for token in displayed_number_spans(answer.answer.answer_text):
                total_numbers += 1
                if _number_is_backed(token, answer.answer.cited_evidence, context_pairs):
                    backed_numbers += 1
                else:
                    unbacked.append((question.qid, token))
    assert total_numbers > 0, "the question set showed no numbers at all"
    match_rate = Decimal(backed_numbers) / Decimal(total_numbers)
    print(
        f"\nEVAL-RESULT nfr3_leg1 total_numbers={total_numbers} "
        f"backed={backed_numbers} unbacked={unbacked} match_rate={match_rate}"
    )
    assert match_rate >= LEG1_MIN_MATCH_RATE, (
        f"leg 1 match rate {match_rate} is below {LEG1_MIN_MATCH_RATE}: {unbacked}"
    )


def test_nfr3_leg2_verifier_catches_planted_wrong_figures(eval_env: EvaluationEnv) -> None:
    """NFR-3 leg 2: the verifier catches >=90% of the planted wrong figures."""
    caught: list[str] = []
    missed: list[str] = []
    with eval_env.session_factory() as db:
        from app.modules.m3_analysis.api import list_latest_metrics
        from app.modules.m4_risk.api import list_latest_findings

        metrics_by_company = {
            ticker: list_latest_metrics(db, eval_env.company_id(ticker))
            for ticker in ("aapl", "msft", "nvda", "googl", "jnj", "jpm")
        }
        findings_by_company = {
            ticker: list_latest_findings(db, eval_env.company_id(ticker))
            for ticker in ("aapl", "msft", "nvda", "googl", "jnj", "jpm")
        }

        def _metric_evidence(ticker: str, metric_id: str) -> Evidence:
            result = next(
                item
                for item in metrics_by_company[ticker]
                if item.metric_id == metric_id
                and item.period_end == max(r.period_end for r in metrics_by_company[ticker])
            )
            return result.evidence

        for probe in PROBES:
            if probe.kind == "number_tampered":
                evidence = _metric_evidence(probe.ticker, probe.metric_id)
                tampered = _tamper_value(evidence.result, probe.tamper)
                statements = [
                    ExplanationStatement(
                        kind="number",
                        text=f"The recorded value is {tampered}.",
                        value=tampered,
                        evidence_index=0,
                    )
                ]
                check_evidence = [evidence]
                check_findings = None
            elif probe.kind == "number_bad_index":
                evidence = _metric_evidence(probe.ticker, probe.metric_id)
                bad_index = 999 if probe.tamper == "index_999" else -1
                statements = [
                    ExplanationStatement(
                        kind="number",
                        text=f"The recorded value is {evidence.result}.",
                        value=evidence.result,
                        evidence_index=bad_index,
                    )
                ]
                check_evidence = [evidence]
                check_findings = None
            elif probe.kind == "evaluative_wrong_label":
                finding = next(
                    item
                    for item in findings_by_company[probe.ticker]
                    if item.rule_id == probe.rule_id
                )
                flipped = (
                    "neutral_observation" if finding.label == "risk_finding" else "risk_finding"
                )
                statements = [
                    ExplanationStatement(
                        kind="evaluative",
                        text=finding.reason,
                        finding_id=finding.finding_id,
                        label=flipped,  # type: ignore[arg-type]
                    )
                ]
                check_evidence = [finding.evidence]
                check_findings = [finding]
            elif probe.kind == "evaluative_unknown_finding":
                statements = [
                    ExplanationStatement(
                        kind="evaluative",
                        text="Finding RULE-009 fired.",
                        finding_id="no-such-finding",
                        label="risk_finding",
                    )
                ]
                check_evidence = []
                check_findings = list(findings_by_company[probe.ticker])
            else:  # causal_unflagged
                statements = [
                    ExplanationStatement(
                        kind="causal",
                        text="Rising revenue caused the cash flow to fall.",
                        hypothesis=False,
                    )
                ]
                check_evidence = []
                check_findings = None
            verified = verify_statements(statements, check_evidence, check_findings)
            assert len(verified.claims) == 1, probe.probe_id
            if verified.claims[0].supported is False:
                assert verified.mode == "deterministic_fallback", probe.probe_id
                caught.append(probe.probe_id)
            else:
                missed.append(probe.probe_id)
        for control in CONTROLS:
            if control.kind == "control_number_correct":
                evidence = _metric_evidence(control.ticker, control.metric_id)
                statements = [
                    ExplanationStatement(
                        kind="number",
                        text=f"The recorded value is {evidence.result}.",
                        value=evidence.result,
                        evidence_index=0,
                    )
                ]
                verified = verify_statements(statements, [evidence], None)
            elif control.kind == "control_evaluative_correct":
                finding = next(
                    item
                    for item in findings_by_company[control.ticker]
                    if item.rule_id == control.rule_id
                )
                statements = [
                    ExplanationStatement(
                        kind="evaluative",
                        text=finding.reason,
                        finding_id=finding.finding_id,
                        label=finding.label,
                    )
                ]
                verified = verify_statements(statements, [finding.evidence], [finding])
            else:  # control_causal_flagged
                statements = [
                    ExplanationStatement(
                        kind="causal",
                        text="Hypothesis: rising revenue may have caused the cash flow to fall.",
                        hypothesis=True,
                    )
                ]
                verified = verify_statements(statements, [], None)
            assert verified.claims[0].supported is True, control.probe_id
            assert verified.mode == "llm_verified", control.probe_id
    catch_rate = Decimal(len(caught)) / Decimal(len(PROBES))
    print(
        f"\nEVAL-RESULT nfr3_leg2 probes={len(PROBES)} caught={len(caught)} "
        f"missed={missed} controls={len(CONTROLS)} catch_rate={catch_rate}"
    )
    assert catch_rate >= LEG2_MIN_CATCH_RATE, (
        f"leg 2 catch rate {catch_rate} is below {LEG2_MIN_CATCH_RATE}: missed {missed}"
    )


def test_nfr3_decimal_token_ignores_identifier_date_and_version_fragments() -> None:
    """m-T20: digit fragments inside RULE-001 / 2024-09-30 / 1.0.0 are not numbers."""
    text = "RULE-001 scored 0.120000 on 2024-09-30, version 1.0.0, and MET-005 moved -0.028."
    assert _DECIMAL_TOKEN.findall(text) == ["0.120000", "-0.028"]
