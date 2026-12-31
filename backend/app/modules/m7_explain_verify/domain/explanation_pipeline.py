"""Separated explanation pipeline with bounded regeneration (P08-001/002/009/018).

One job: run composition and verification as separate stages.
Understanding, retrieval and computation happen before this module
(the planner, retrieval and deterministic tools); here a composer
drafts bound sentences, the verifier checks every sentence, and a
blocked draft may be regenerated a bounded number of times. Nothing
streams unchecked: only a fully verified draft, a verified partial
(the supported sentences plus a plain limitation), or the
deterministic fallback text is ever returned. Answers are specific
to issue, period and expertise: the same facts and citations are
worded simply for a student and with formula/denominator detail for
an analyst. False premises and uncertainty are named, not echoed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.modules.m7_explain_verify.domain.fallback_metrics import FallbackMetrics
from app.modules.m7_explain_verify.domain.sentence_evidence import (
    BoundSentence,
    EvidenceFact,
    SentenceCheck,
    verify_bound_sentences,
)

# A composer receives the facts and the previous failures (empty on
# the first attempt) and returns bound sentences. It may be a model
# adapter or deterministic templates; either way its output is
# verified before anything is displayed.
Composer = Callable[[list[EvidenceFact], tuple[str, ...]], list[BoundSentence]]

MAX_REGENERATIONS = 2

_LIMITATION = {
    "en": "Part of this could not be verified from the available evidence, so it is not stated.",
    "ur": "اس کا کچھ حصہ دستیاب شواہد سے تصدیق نہیں ہو سکا، اس لیے وہ بیان نہیں کیا گیا۔",
}
_UNCERTAINTY = {
    "en": (
        "Where data is missing or sources disagree, the figure is "
        "not available rather than guessed."
    ),
    "ur": "جہاں ڈیٹا موجود نہ ہو یا ماخذ اختلاف کریں، عدد اندازے کے بجائے دستیاب نہیں ہوتا ہے۔",
}
_FALSE_PREMISE = {
    "en": (
        "That starting point does not match the verified evidence, "
        "so here is what the evidence shows."
    ),
    "ur": "یہ بنیاد تصدیق شدہ شواہد سے میل نہیں کھاتی، اس لیے یہاں وہ ہے جو شواہد دکھاتے ہیں۔",
}


@dataclass(frozen=True)
class PipelineResult:
    """Final answer text with its checks and how it was reached."""

    answer_text: str
    mode: str  # verified | verified_partial | deterministic_fallback
    checks: tuple[SentenceCheck, ...]
    attempts: int
    fallback_reason: str = ""


def expertise_prefix(expertise: str, issue: str, period: str, language: str = "en") -> str:
    """Issue+period+expertise framing; facts and citations unchanged."""
    if language == "ur":
        return f"{issue} — مدت {period}۔"
    if expertise == "student":
        return f"In simple words, for {issue} in {period}:"
    if expertise == "analyst":
        return f"For {issue} in {period}, with formula and denominator detail:"
    return f"For {issue} in {period}:"


def run_explanation_pipeline(
    composer: Composer,
    facts: list[EvidenceFact],
    *,
    fallback_text: str,
    issue: str = "this figure",
    period: str = "",
    expertise: str = "general",
    language: str = "en",
    false_premise: bool = False,
    uncertain: bool = False,
    max_regenerations: int = MAX_REGENERATIONS,
    metrics: FallbackMetrics | None = None,
) -> PipelineResult:
    """Compose, verify, regenerate boundedly, else partial/fallback.

    A draft with every sentence supported is displayed whole. After
    the bounded regenerations, supported sentences may be shown as a
    verified partial with the limitation named — blocked sentence
    text is never included. With no supported sentence the
    deterministic fallback answers and the reason is recorded.
    """
    lang = language if language in _LIMITATION else "en"
    failures: tuple[str, ...] = ()
    attempts = 0
    last_checks: tuple[SentenceCheck, ...] = ()
    last_sentences: list[BoundSentence] = []
    for attempt in range(max_regenerations + 1):
        attempts = attempt + 1
        try:
            sentences = composer(facts, failures)
        except Exception:
            # Model/composer failure is a genuine failure: fallback.
            if metrics is not None:
                metrics.record_fallback("model_unavailable")
            return PipelineResult(
                fallback_text, "deterministic_fallback", (), attempts, "model_unavailable"
            )
        checks = verify_bound_sentences(sentences, facts)
        last_checks = tuple(checks)
        last_sentences = sentences
        if sentences and all(check.supported for check in checks):
            if metrics is not None:
                metrics.record_verified()
            parts = []
            if false_premise:
                parts.append(_FALSE_PREMISE[lang])
            if period:
                parts.append(expertise_prefix(expertise, issue, period, lang))
            parts.extend(sentence.text for sentence in sentences)
            if uncertain:
                parts.append(_UNCERTAINTY[lang])
            return PipelineResult(" ".join(parts), "verified", last_checks, attempts)
        failures = tuple(failure for check in checks for failure in check.failures) or (
            "empty draft",
        )
    supported = [
        sentence.text
        for sentence, check in zip(last_sentences, last_checks, strict=True)
        if check.supported
    ]
    if supported:
        if metrics is not None:
            metrics.record_fallback("verification_blocked")
        text = " ".join([*supported, _LIMITATION[lang]])
        return PipelineResult(
            text, "verified_partial", last_checks, attempts, "verification_blocked"
        )
    if metrics is not None:
        metrics.record_fallback("verification_blocked")
    return PipelineResult(
        fallback_text, "deterministic_fallback", last_checks, attempts, "verification_blocked"
    )
