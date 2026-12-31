"""Phase 08: profit reconciliation, sentence binding, pipeline, metrics."""

from decimal import Decimal

import pytest

from app.modules.m7_explain_verify.domain.explanation_pipeline import (
    run_explanation_pipeline,
)
from app.modules.m7_explain_verify.domain.fallback_metrics import FallbackMetrics
from app.modules.m7_explain_verify.domain.profit_reconciliation import (
    classify_attribution,
    reconcile_profit,
)
from app.modules.m7_explain_verify.domain.sentence_evidence import (
    BoundSentence,
    EvidenceFact,
    verify_bound_sentences,
)

pytestmark = pytest.mark.unit

D = Decimal


def test_profit_reconciliation_contributions_and_residual() -> None:
    """P08-003..007: revenue/costs/expenses/financing/tax walk."""
    previous = {
        "revenue": D("1000"),
        "cost_of_goods_sold": D("600"),
        "operating_expenses": D("200"),
        "interest_expense": D("50"),
        "income_tax_expense": D("30"),
        "net_income": D("120"),
    }
    current = {
        "revenue": D("900"),
        "cost_of_goods_sold": D("620"),
        "operating_expenses": D("210"),
        "interest_expense": D("60"),
        "income_tax_expense": D("10"),
        "net_income": D("0"),
    }
    result = reconcile_profit(previous, current, currency="USD", period_label="2024")
    by_key = {c.line_key: c.contribution for c in result.contributions}
    assert by_key == {
        "revenue": D("-100"),
        "cost_of_goods_sold": D("-20"),
        "operating_expenses": D("-10"),
        "interest_expense": D("-10"),
        "income_tax_expense": D("20"),
    }
    assert result.net_income_change == D("-120")
    assert result.explained_change == D("-120")
    assert result.unexplained_residual == D("0")
    assert result.complete is True
    assert all(c.kind == "arithmetic_contribution" for c in result.contributions)
    assert any("arithmetic contribution" in line for line in result.summary_lines())


def test_profit_reconciliation_missing_lines_stay_unexplained() -> None:
    """Missing reported lines are named, never allocated by guess."""
    result = reconcile_profit(
        {"revenue": D("100"), "net_income": D("10")},
        {"revenue": D("90"), "net_income": D("5")},
    )
    assert result.complete is False
    assert result.unexplained_residual == D("5")
    assert any("not available" in line for line in result.summary_lines())
    assert any("Unexplained residual" in line for line in result.summary_lines())


def test_attribution_kinds_are_distinguished() -> None:
    """P08-008: arithmetic vs management vs association vs unsupported."""
    assert (
        classify_attribution("Revenue contributed -100 of the change.") == "arithmetic_contribution"
    )
    assert classify_attribution("Costs rose.", management_sourced=True) == "management_attribution"
    assert classify_attribution("Profit moved with inflation.") == "association"
    assert classify_attribution("Profit fell because demand collapsed.") == (
        "unsupported_causality"
    )


FACT = EvidenceFact(
    entity="Apple",
    period="2024",
    value=D("0.25"),
    unit="ratio",
    currency="USD",
    denominator="revenue",
    formula="Net income / Revenue",
    source="SEC EDGAR",
)


def _check(text: str, index: int | None = 0, facts: list[EvidenceFact] | None = None) -> bool:
    return verify_bound_sentences([BoundSentence(text, index)], facts or [FACT])[0].supported


def test_sentence_binding_entity_period_sign_unit_denominator() -> None:
    """P08-010..016: each mismatch blocks; the bound sentence passes."""
    assert _check("Apple net margin was 25% of revenue in 2024.") is True
    # Unbound factual sentence.
    assert _check("Apple net margin was 25% in 2024.", index=None) is False
    # Wrong entity.
    assert _check("Microsoft net margin was 25% in 2024.") is False
    # Wrong period.
    assert _check("Apple net margin was 25% in 2023.") is False
    # Wrong currency symbol for USD evidence is fine; euro blocks.
    assert _check("Apple profit was €5 in 2024.") is False
    # Percent on a currency fact blocks.
    money = EvidenceFact(
        entity="Apple", period="2024", value=D("100"), unit="currency", currency="USD"
    )
    assert _check("Apple profit was 25% in 2024.", facts=[money]) is False
    # Denominator mismatch blocks.
    assert _check("Apple margin was 25% per total assets in 2024.") is False
    # Magnitude mismatch blocks.
    big = EvidenceFact(
        entity="Apple", period="2024", value=D("1000000"), unit="currency", currency="USD"
    )
    assert _check("Apple revenue was $5 billion in 2024.", facts=[big]) is False
    assert _check("Apple revenue was $1 million in 2024.", facts=[big]) is True


def test_sentence_binding_rejects_invented_links_and_causality() -> None:
    """P08-017: invented links, dangling citations, unsupported cause."""
    assert _check("Apple margin was 25% in 2024 [9].") is False
    assert _check("Apple margin was 25% in 2024. See https://example.invalid/x") is False
    assert _check("Apple profit fell in 2024 because demand collapsed completely.") is False
    assert _check("You should buy Apple shares now.") is False


def test_pipeline_bounded_regeneration_partial_and_fallback() -> None:
    """P08-018/019: never stream unchecked; partial/fallback recorded."""
    metrics = FallbackMetrics()
    attempts = {"n": 0}

    def flaky_composer(
        _facts: list[EvidenceFact], failures: tuple[str, ...]
    ) -> list[BoundSentence]:
        attempts["n"] += 1
        if attempts["n"] == 1:
            assert failures == ()
            return [BoundSentence("Microsoft margin was 25% in 2024.", 0)]
        assert failures  # verifier failures are fed back for regeneration
        return [BoundSentence("Apple net margin was 25% of revenue in 2024.", 0)]

    result = run_explanation_pipeline(
        flaky_composer,
        [FACT],
        fallback_text="Fallback.",
        issue="net margin",
        period="2024",
        expertise="student",
        metrics=metrics,
    )
    assert result.mode == "verified"
    assert result.attempts == 2
    assert "In simple words" in result.answer_text
    assert metrics.snapshot().verified == 1

    def always_bad(_facts: list[EvidenceFact], _failures: tuple[str, ...]) -> list[BoundSentence]:
        return [
            BoundSentence("Apple net margin was 25% of revenue in 2024.", 0),
            BoundSentence("Microsoft margin was 99% in 2024.", 0),
        ]

    partial = run_explanation_pipeline(
        always_bad, [FACT], fallback_text="Fallback.", metrics=metrics
    )
    assert partial.mode == "verified_partial"
    assert partial.attempts == 3  # first try + bounded regenerations
    assert "Microsoft" not in partial.answer_text
    assert "could not be verified" in partial.answer_text
    assert metrics.snapshot().fallback_by_reason["verification_blocked"] == 1

    def broken(_facts: list[EvidenceFact], _failures: tuple[str, ...]) -> list[BoundSentence]:
        raise RuntimeError("model unavailable")

    failed = run_explanation_pipeline(broken, [FACT], fallback_text="Fallback.", metrics=metrics)
    assert failed.mode == "deterministic_fallback"
    assert failed.fallback_reason == "model_unavailable"
    snapshot = metrics.snapshot()
    assert snapshot.fallback_total == 2
    assert 0 < snapshot.fallback_rate < 1


def test_pipeline_false_premise_uncertainty_and_expertise() -> None:
    """P08-002/009: same facts, expertise wording, premise/uncertainty."""

    def composer(_facts: list[EvidenceFact], _failures: tuple[str, ...]) -> list[BoundSentence]:
        return [BoundSentence("Apple net margin was 25% of revenue in 2024.", 0)]

    student = run_explanation_pipeline(
        composer,
        [FACT],
        fallback_text="Fallback.",
        issue="net margin",
        period="2024",
        expertise="student",
        false_premise=True,
        uncertain=True,
    )
    analyst = run_explanation_pipeline(
        composer,
        [FACT],
        fallback_text="Fallback.",
        issue="net margin",
        period="2024",
        expertise="analyst",
    )
    assert "does not match the verified evidence" in student.answer_text
    assert "not available rather than guessed" in student.answer_text
    assert "25%" in student.answer_text and "25%" in analyst.answer_text
    assert "denominator detail" in analyst.answer_text


def test_live_llm_path_sentence_evidence_and_bounded_regeneration() -> None:
    """Round 2: sentence pipeline gates the live LLM draft path (P08-010..018).

    A draft stating the right figure under the wrong year is blocked by
    sentence-evidence even though the structured verifier passes it;
    the bounded regeneration redrafts with the failure named and the
    corrected draft is shown. An always-wrong adapter falls back after
    the bound, never streaming unchecked text.
    """
    from app.contracts.assistant import ExplanationStatement, LlmCallRecord
    from app.modules.m7_explain_verify import api as m7_api
    from app.modules.m7_explain_verify.adapters.llm_adapter import (
        EvidenceContext,
        LlmDraft,
        LlmPrompt,
    )
    from tests.unit.m6_evidence.example_inputs import make_evidence

    evidence = make_evidence(result="0.25", formula="Net income / Revenue")
    context = EvidenceContext(
        metric_id="MET-005",
        metric_name="Net margin",
        period="2024-09-30",
        unit="ratio",
        currency="USD",
        issuer="AAPL",
    )

    class _Adapter:
        model_name = "controlled-test-adapter"
        model_version = "test"

        def __init__(self, drafts: list[list[ExplanationStatement]]) -> None:
            self.drafts = drafts
            self.calls = 0
            self.questions: list[str | None] = []

        def explain(self, prompt: LlmPrompt, deadline_seconds: float | None = None) -> LlmDraft:
            del deadline_seconds
            self.questions.append(prompt.question)
            draft = self.drafts[min(self.calls, len(self.drafts) - 1)]
            self.calls += 1
            return LlmDraft(statements=list(draft))

        def describe_call(
            self, prompt: LlmPrompt, draft: LlmDraft, response_ms: float
        ) -> LlmCallRecord:
            return LlmCallRecord(
                model_name=self.model_name,
                model_version=self.model_version,
                tokens_used=0,
                response_ms=response_ms,
                estimated_cost=Decimal("0"),
            )

    wrong_year = [
        ExplanationStatement(
            kind="number",
            text="Apple net margin was 0.25 of revenue in 2023.",
            value="0.25",
            evidence_index=0,
        )
    ]
    right_year = [
        ExplanationStatement(
            kind="number",
            text="Apple net margin was 0.25 of revenue in 2024.",
            value="0.25",
            evidence_index=0,
        )
    ]
    adapter = _Adapter([wrong_year, right_year])
    explanation = m7_api.explain_evidence(
        subject="test",
        question="What is Apple net margin?",
        evidence=[evidence],
        contexts=[context],
        fallback_text="Fallback text.",
        adapter=adapter,
    )
    assert explanation.mode == "llm_verified"
    assert "2024" in explanation.answer_text
    assert adapter.calls == 2
    assert adapter.questions[1] is not None
    assert "period mismatch" in adapter.questions[1]

    always_wrong = _Adapter([wrong_year])
    blocked = m7_api.explain_evidence(
        subject="test",
        question="What is Apple net margin?",
        evidence=[evidence],
        contexts=[context],
        fallback_text="Fallback text.",
        adapter=always_wrong,
    )
    assert blocked.mode == "deterministic_fallback"
    assert blocked.answer_text == "Fallback text."
    assert always_wrong.calls == 3  # first draft + bounded regenerations
    assert any(not claim.supported for claim in blocked.claims)
