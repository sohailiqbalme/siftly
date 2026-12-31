"""Deterministic claim verifier (FR-11, M7-02).

Plain code, never a model. Every statement in a generated draft is
checked against the Evidence (and, for evaluative statements, the
findings) it is given — including the displayed text itself:

- A `number` statement's text must contain the verified value — exact,
  or exactly a canonical plain display form of it in its
  unit/currency/metric context (``67.8%``, ``≈ $19.3 billion``,
  ``1.22×``, ``8 of 9``; see ``app.core.plain_format``) — and no other
  figure. A percent, multiple, score or currency symbol invented for
  a value whose context does not allow it (a margin shown as money, a
  score shown as a percent, cash flow in the wrong currency) blocks
  exactly like a wrong figure. A schema-valid
  draft whose text was tampered with (a different figure in the words
  than in the value field, a wrong percent or compact amount, or an
  extra unverified figure alongside) is blocked.
- `plain`, `evaluative` and `causal` statements no longer pass
  unchecked: every figure in their text must be evidence-linked (it
  appears in the given Evidence results, inputs or provenance, or in
  the linked finding's reason, or it is a canonical plain form of an
  evidence result), and causal connectives are blocked outside a
  flagged hypothesis.
- Every kind passes the advice/prediction/personal-advice output
  guard on its text (English and Urdu patterns).
- A period claim in the text (a date, month-year, quarter or bare
  year) must match the evidence period when that period is known —
  from the caller's per-record `periods`, a `period_end` /
  `target_period_end` evidence input, or the linked finding's
  period. The verified figure under the wrong reporting year blocks
  exactly like a wrong figure (see ``period_guard``). When no
  evidence period is known there is nothing honest to check
  against, so no period claim is judged.

An unsupported claim is blocked: the returned `ClaimCheckResult`
carries `supported=False` and a reason, and the caller replaces the
whole answer with the deterministic fallback — blocked text is never
displayed.
"""

import re
from datetime import date, datetime

from app.contracts.assistant import ClaimCheckResult, ExplanationStatement
from app.contracts.evidence import Evidence
from app.contracts.risk import RiskFinding
from app.core.plain_format import DisplayContext
from app.modules.m7_explain_verify.domain.number_match import (
    canonical_forms_for_results,
    displayed_form_traces,
    values_match_at_stored_precision,
)
from app.modules.m7_explain_verify.domain.period_guard import (
    duration_claim_failure,
    period_claim_failure,
)
from app.modules.m7_explain_verify.domain.text_guard import (
    advice_or_prediction_in,
    causal_claim_in,
    displayed_number_spans,
    internal_label_in,
    numeric_tokens,
)

_INTERNAL_LABEL_STRIP = re.compile(
    r"\s*\(\s*(?:MET|RULE|VAL|FR|RM|AUD|OBS|DERIVED)-\d+(?:\.\d+)?\s*\)"
    r"|\b(?:MET|RULE|VAL|FR|RM|AUD|OBS|DERIVED)-\d+(?:\.\d+)?\b"
)


def _blocked(
    statement: ExplanationStatement,
    reason: str,
    supporting_evidence_index: int | None = None,
) -> ClaimCheckResult:
    return ClaimCheckResult(
        claim_text=statement.text,
        supported=False,
        supporting_evidence_index=supporting_evidence_index,
        reason=reason,
    )


def _record_tokens(record: Evidence) -> set[str]:
    """Numeric tokens one Evidence record can support in displayed text.

    The result, the input values and the provenance strings (source,
    filing, formula, version) — plus the input *names*, which carry
    provenance identifiers of their own: a peer comparison records each
    peer as ``peer.<company_id>.value``, so a not-comparable reason
    naming that peer (``sec:0001652044``) quotes an identifier the
    cited evidence itself contains, not an unverified quantity. An
    identifier or figure absent from the record stays unlinked and
    still blocks.
    """
    tokens: set[str] = set()
    # `*_source` inputs are provenance labels (the source concept tag),
    # never observations: their digits must not support a displayed
    # figure (RM-03 / AUD-030).
    observation_inputs = [
        item
        for key, value in record.inputs.items()
        if not key.endswith("_source")
        for item in (key, value)
    ]
    for field in (
        record.result,
        record.source,
        record.filing_or_field,
        record.formula,
        record.version,
        *observation_inputs,
    ):
        tokens.update(numeric_tokens(field))
    return tokens


def _evidence_linked_tokens(evidence: list[Evidence], findings: list[RiskFinding]) -> set[str]:
    """Every numeric token the given evidence/findings can support in text.

    Each Evidence record's tokens (see `_record_tokens`), plus each
    finding's name, deterministic reason and its own Evidence record.
    A token in displayed text that is not in this set (and does not
    match one at stored precision) is an unverified number and blocks
    the statement.
    """
    linked: set[str] = set()
    for record in evidence:
        linked.update(_record_tokens(record))
    for finding in findings:
        linked.update(numeric_tokens(finding.name))
        linked.update(numeric_tokens(finding.reason))
        linked.update(_record_tokens(finding.evidence))
    return linked


def _unlinked_span(text: str, linked: set[str], forms: frozenset[str]) -> str | None:
    """The first displayed figure in `text` with no evidence link, if any.

    A bare figure is linked when its token appears in the evidence (or
    matches a linked token at stored precision). A figure with a plain
    display affix (``%``, ``×``, a currency symbol, a scale word, an
    ``of 9`` score tail) is linked only as a whole: it must be a
    canonical plain form of an evidence result, so stripping the affix
    can never turn an unverified conversion into a linked token.
    """
    for span in displayed_number_spans(text):
        if span in forms:
            continue
        if any(affix in span for affix in ("%", "×", "$", "€", "£", "≈", " ")):
            return span
        if span in linked:
            continue
        if any(values_match_at_stored_precision(span, known) for known in linked):
            continue
        return span
    return None


def _supporting_index_for_text(
    text: str,
    evidence: list[Evidence],
    contexts: list[DisplayContext | None] | None = None,
) -> int | None:
    """Evidence index a plain/causal statement's numbers link to, if any.

    A statement quoting evidence provenance (a formula, a filing
    reference) or a linked figure cites that record, so
    `cited_evidence` backs every number shown. The record with the
    most shared numeric tokens wins; ties go to the first.
    """
    tokens = set(numeric_tokens(text))
    spans = set(displayed_number_spans(text))
    best_index: int | None = None
    best_shared = 0
    for index, record in enumerate(evidence):
        shared = len(tokens & _record_tokens(record))
        context = contexts[index] if contexts is not None and index < len(contexts) else None
        shared += len(spans & canonical_forms_for_results([record.result], [context]))
        # A citation line quoting the record's formula or source cites
        # that record even when it carries no figure of its own.
        # Citation lines show the plain formula/source (internal codes
        # removed, SEC_EDGAR as SEC EDGAR), so match that plain form too.
        plain_formula = _INTERNAL_LABEL_STRIP.sub("", record.formula).strip(" .")
        if record.formula and (record.formula in text or plain_formula in text):
            shared += 1
        plain_source = record.source.replace("_", " ")
        if record.source and (record.source in text or plain_source in text):
            shared += 1
        if shared > best_shared:
            best_shared = shared
            best_index = index
    return best_index


def _text_guard_failure(
    statement: ExplanationStatement, linked: set[str], forms: frozenset[str]
) -> str | None:
    """Advice/prediction and unlinked-number failure reason for the text."""
    if advice_or_prediction_in(statement.text):
        return "statement text contains advice, a price prediction, or personal advice"
    if internal_label_in(statement.text):
        return "statement text contains an internal label"
    span = _unlinked_span(statement.text, linked, forms)
    if span is not None:
        return f"statement text contains an unverified number ({span})"
    return None


def _parse_period(value: date | str | None) -> date | None:
    """One evidence period as a date, or None when absent/unreadable.

    Accepts a date or an ISO date/datetime string; anything else
    (``"none"``, ``"not available"``, free text) is unknown, never
    guessed.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _record_periods(
    record: Evidence,
    explicit: date | str | None,
    findings: list[RiskFinding],
) -> frozenset[date]:
    """Reporting periods one Evidence record may be displayed under.

    The caller's explicit period for the record, a ``period_end`` /
    ``target_period_end`` evidence input (peer comparison evidence
    records its target period; peer records' own periods are not the
    target figure's period and do not count), and — when the record
    is a finding's Evidence — that finding's period and affected
    periods. Empty when the period is not known.
    """
    periods: set[date] = set()
    parsed = _parse_period(explicit)
    if parsed is not None:
        periods.add(parsed)
    for key in ("period_end", "target_period_end"):
        parsed = _parse_period(record.inputs.get(key))
        if parsed is not None:
            periods.add(parsed)
    for finding in findings:
        if finding.evidence == record:
            periods.add(finding.period_end)
            periods.update(finding.affected_periods)
    return frozenset(periods)


# Catalogue metric names (config/metrics.yaml is the registry; these
# plain labels mirror templates.py). A number statement naming a
# different metric than its evidence context blocks: the right figure
# under the wrong metric name is a wrong claim (RM-03).
_METRIC_NAMES = (
    "revenue growth",
    "net income growth",
    "gross margin",
    "operating margin",
    "net margin",
    "return on equity",
    "return on assets",
    "return on invested capital",
    "current ratio",
    "quick ratio",
    "debt-to-equity",
    "debt-to-assets",
    "interest coverage",
    "operating cash flow",
    "free cash flow margin",
    "free cash flow",
    "asset turnover",
    "inventory turnover",
    "receivables turnover",
    "price-to-earnings",
    "price-to-book",
    "dividend yield",
    "piotroski f-score",
    "altman z-score",
    "sloan accrual ratio",
)


def _metric_name_failure(text: str, expected_name: str) -> str | None:
    """Failure when text names a catalogue metric other than the expected one."""
    if not expected_name:
        return None
    lowered = text.lower()
    expected = expected_name.lower()
    if not any(name in expected for name in _METRIC_NAMES):
        return None  # unknown/registry label: nothing honest to check against
    matched = [name for name in _METRIC_NAMES if name in lowered]
    if not matched:
        return None
    longest = max(matched, key=len)
    if longest not in expected:
        return f"statement text names {longest!r} but the evidence is {expected_name!r}"
    return None


def _check_number(
    statement: ExplanationStatement,
    evidence: list[Evidence],
    contexts: list[DisplayContext | None] | None = None,
    allowed_periods: frozenset[date] = frozenset(),
) -> ClaimCheckResult:
    """A number claim needs a matching Evidence result and clean text.

    The statement's value field must match the Evidence result at
    stored precision, and every figure in the displayed text must
    trace to that same result: the exact value, or exactly a canonical
    plain form of it (percent, compact currency, ratio, score). A
    wrong percent, a wrong compact amount, or an extra invented figure
    is blocked even when the structured value field is honest. A
    period claim in the text must likewise match this record's
    evidence period when it is known: the right figure under the
    wrong reporting year is blocked.
    """
    index = statement.evidence_index
    if index is None or statement.value is None:
        # No assert: the contract validator normally guarantees both, but
        # under `python -O` an assert would vanish and a bad draft would
        # crash the check instead of being blocked.
        return _blocked(statement, "number statement has no value or evidence index")
    if index < 0 or index >= len(evidence):
        return _blocked(statement, f"no evidence at index {index}")
    record = evidence[index]
    if not values_match_at_stored_precision(statement.value, record.result):
        return _blocked(statement, "value does not match the evidence result", index)
    if advice_or_prediction_in(statement.text):
        return _blocked(
            statement,
            "statement text contains advice, a price prediction, or personal advice",
            index,
        )
    if internal_label_in(statement.text):
        return _blocked(statement, "statement text contains an internal label", index)
    if causal_claim_in(statement.text):
        return _blocked(statement, "number statement text makes an unchecked causal claim", index)
    period_failure = period_claim_failure(statement.text, allowed_periods)
    if period_failure is not None:
        return _blocked(statement, period_failure, index)
    context = contexts[index] if contexts is not None and index < len(contexts) else None
    if context is not None:
        duration_failure = duration_claim_failure(statement.text, {context.period_type})
        if duration_failure is not None:
            return _blocked(statement, duration_failure, index)
        metric_failure = _metric_name_failure(statement.text, context.metric_name)
        if metric_failure is not None:
            return _blocked(statement, metric_failure, index)
    spans = displayed_number_spans(statement.text)
    if not spans:
        return _blocked(
            statement,
            "statement text does not contain the verified value",
            index,
        )
    if any(not displayed_form_traces(span, record.result, context) for span in spans):
        return _blocked(
            statement,
            "statement text contains a number other than the verified value",
            index,
        )
    return ClaimCheckResult(
        claim_text=statement.text,
        supported=True,
        supporting_evidence_index=index,
    )


def _check_evaluative(
    statement: ExplanationStatement,
    evidence: list[Evidence],
    findings: list[RiskFinding],
    linked: set[str],
    forms: frozenset[str],
) -> ClaimCheckResult:
    """An evaluative claim needs a finding with the claimed id and label.

    The text is checked too: no advice/prediction, no causal claim,
    every number in the words must be evidence-linked, and a period
    claim must match the finding's period (or an affected period).
    When the finding's Evidence is in the evidence list, its index is
    recorded as the supporting evidence for citation.
    """
    if statement.finding_id is None or statement.label is None:
        # No assert: the contract validator normally guarantees both, but
        # under `python -O` an assert would vanish and a bad draft would
        # crash the check instead of being blocked.
        return _blocked(statement, "evaluative statement has no finding id or label")
    for finding in findings:
        if finding.finding_id == statement.finding_id:
            if finding.label != statement.label:
                return _blocked(statement, "finding label does not match the claim")
            failure = _text_guard_failure(statement, linked, forms)
            if failure is None:
                failure = period_claim_failure(
                    statement.text,
                    frozenset({finding.period_end, *finding.affected_periods}),
                )
            if failure is None and causal_claim_in(statement.text):
                failure = "evaluative statement text makes an unchecked causal claim"
            if failure is not None:
                return _blocked(statement, failure)
            supporting = next(
                (i for i, record in enumerate(evidence) if record == finding.evidence),
                None,
            )
            return ClaimCheckResult(
                claim_text=statement.text,
                supported=True,
                supporting_evidence_index=supporting,
            )
    return _blocked(statement, f"no finding {statement.finding_id} in the evidence")


def _check_causal(
    statement: ExplanationStatement,
    evidence: list[Evidence],
    linked: set[str],
    forms: frozenset[str],
    contexts: list[DisplayContext | None] | None = None,
    allowed_periods: frozenset[date] = frozenset(),
    allowed_types: frozenset[str] = frozenset(),
) -> ClaimCheckResult:
    """A causal claim is supported only when flagged as a hypothesis.

    Even a flagged hypothesis carries no unverified number, no
    advice/prediction and no wrong-period claim in its text; it is
    displayed marked "Hypothesis: " by the assembler.
    """
    if not statement.hypothesis:
        return _blocked(
            statement,
            "causal claim beyond the evidence is not marked as a hypothesis",
        )
    failure = _text_guard_failure(statement, linked, forms)
    if failure is None:
        failure = period_claim_failure(statement.text, allowed_periods)
    if failure is None:
        failure = duration_claim_failure(statement.text, allowed_types)
    if failure is not None:
        return _blocked(statement, failure)
    return ClaimCheckResult(
        claim_text=statement.text,
        supported=True,
        supporting_evidence_index=_supporting_index_for_text(statement.text, evidence, contexts),
    )


def _check_plain(
    statement: ExplanationStatement,
    evidence: list[Evidence],
    linked: set[str],
    forms: frozenset[str],
    contexts: list[DisplayContext | None] | None = None,
    allowed_periods: frozenset[date] = frozenset(),
    allowed_types: frozenset[str] = frozenset(),
) -> ClaimCheckResult:
    """A plain statement is checked, never auto-passed.

    It may carry no advice/prediction, no causal claim, no number
    that is not evidence-linked, and no period claim outside the
    evidence periods (when every record's period is known).
    """
    failure = _text_guard_failure(statement, linked, forms)
    if failure is None:
        failure = period_claim_failure(statement.text, allowed_periods)
    if failure is None:
        failure = duration_claim_failure(statement.text, allowed_types)
    if failure is None and causal_claim_in(statement.text):
        failure = "plain statement text makes an unchecked causal claim"
    if failure is not None:
        return _blocked(statement, failure)
    return ClaimCheckResult(
        claim_text=statement.text,
        supported=True,
        supporting_evidence_index=_supporting_index_for_text(statement.text, evidence, contexts),
    )


def verify_statements(
    statements: list[ExplanationStatement],
    evidence: list[Evidence],
    findings: list[RiskFinding] | None = None,
    contexts: list[DisplayContext | None] | None = None,
    periods: list[date | str | None] | None = None,
) -> list[ClaimCheckResult]:
    """Verify every statement in a draft, in order, one result each.

    `contexts` aligns by index with `evidence` and carries each
    figure's metric/unit/currency, so a displayed form traces only in
    its own family. Evidence without a context (including every
    finding's evidence) traces only as the exact/plain form.

    `periods` likewise aligns by index with `evidence` and carries
    each figure's reporting period-end (a date or ISO string; None
    or "" when not available), so a period claim in the displayed
    text is checked against the period the figure actually belongs
    to. A record's period may also come from its own
    ``period_end``/``target_period_end`` evidence input or from a
    linked finding. A number statement is checked against its own
    record's period; an evaluative statement against its finding's;
    a plain/causal statement against the union of all evidence
    periods, but only when every record's period is known — with
    partial knowledge the union would be an incomplete allow-list
    and could block a correct period the caller simply did not
    supply, so those statements' period claims stay unjudged rather
    than guessed at.
    """
    chosen_findings = list(findings) if findings is not None else []
    linked = _evidence_linked_tokens(evidence, chosen_findings)
    forms = canonical_forms_for_results(
        [record.result for record in evidence]
        + [finding.evidence.result for finding in chosen_findings],
        list(contexts) + [None] * len(chosen_findings) if contexts is not None else None,
    )
    record_periods = [
        _record_periods(
            record,
            periods[index] if periods is not None and index < len(periods) else None,
            chosen_findings,
        )
        for index, record in enumerate(evidence)
    ]
    all_periods_known = bool(record_periods) and all(record_periods)
    shared_periods: frozenset[date] = (
        frozenset().union(*record_periods) if all_periods_known else frozenset()
    )
    record_types = [
        (context.period_type if context is not None else "")
        for context in (
            contexts[index] if contexts is not None and index < len(contexts) else None
            for index in range(len(evidence))
        )
    ]
    shared_types: frozenset[str] = (
        frozenset(record_types) if record_types and all(record_types) else frozenset()
    )
    checks: list[ClaimCheckResult] = []
    for statement in statements:
        if statement.kind == "number":
            index = statement.evidence_index
            allowed = (
                record_periods[index]
                if index is not None and 0 <= index < len(record_periods)
                else frozenset()
            )
            checks.append(_check_number(statement, evidence, contexts, allowed))
        elif statement.kind == "evaluative":
            checks.append(_check_evaluative(statement, evidence, chosen_findings, linked, forms))
        elif statement.kind == "causal":
            checks.append(
                _check_causal(
                    statement, evidence, linked, forms, contexts, shared_periods, shared_types
                )
            )
        elif statement.kind == "plain":
            checks.append(
                _check_plain(
                    statement, evidence, linked, forms, contexts, shared_periods, shared_types
                )
            )
        else:
            checks.append(_blocked(statement, f"unknown statement kind {statement.kind!r}"))
    return checks
