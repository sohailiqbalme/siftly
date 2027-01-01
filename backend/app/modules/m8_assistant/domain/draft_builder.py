"""Deterministic cited-answer drafts (FR-12, M8-02).

Each builder turns loaded, validated results into a draft of typed
`ExplanationStatement`s for M7's `verify_statements`. The value field
copies the Evidence result string verbatim and the displayed text
shows its plain form (``67.8%``, ``$19.3 billion``) through the shared
formatter — calculate nothing, invent nothing. A number statement is
only ever built from an Evidence result it will be checked against, so
a draft that passes verification shows exactly the figures its
evidence supports.

The peer range (min to max) has no Evidence result string of its own —
M5's comparison evidence result is the peer median — so the builder
checks the range deterministically against the peer values before
displaying it: a range that does not equal the min/max of the peer
values makes that metric not comparable, never a shown number. A range
that checks out gets its own derived Evidence records (minimum and
maximum of the peer values, provenance copied from the comparison
evidence), so every displayed figure is a number statement whose text
contains exactly its verified value and nothing else numeric — the
M7 displayed-text guard requirement. Formula/source citations travel
as separate plain statements.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from app.contracts.assistant import ExplanationStatement
from app.contracts.evidence import Evidence
from app.contracts.metrics import MetricResult
from app.contracts.peers import PeerMetricComparison
from app.contracts.risk import RiskFinding
from app.core.plain_format import DisplayContext, format_plain_number
from app.modules.m8_assistant.domain import templates
from app.modules.m8_assistant.domain.line_items import LineItem


@dataclass(frozen=True)
class CitedDraft:
    """A draft plus the evidence and findings its claims check against.

    `contexts` aligns by index with `evidence` (metric/unit per figure)
    so the M7 verifier traces each displayed form in its own family.
    """

    statements: list[ExplanationStatement]
    evidence: list[Evidence]
    findings: list[RiskFinding] = field(default_factory=list)
    contexts: list[DisplayContext] = field(default_factory=list)
    # Reporting period per evidence record, aligned by index, so the
    # verifier can block a figure shown under the wrong period.
    periods: list[date | str | None] = field(default_factory=list)
    # Deterministic corrections/notes that must survive verbatim in
    # the final answer on both LLM and fallback paths (AUD-003).
    required_notes: tuple[str, ...] = ()


def _is_decimal(text: str) -> bool:
    """Return True when `text` parses as a Decimal number."""
    try:
        Decimal(text)
    except InvalidOperation:
        return False
    return True


def merge_drafts(*drafts: CitedDraft) -> CitedDraft:
    """Concatenate drafts, shifting number-statement evidence indices to the merged list."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    findings: list[RiskFinding] = []
    contexts: list[DisplayContext] = []
    periods: list[date | str | None] = []
    required_notes: list[str] = []
    for draft in drafts:
        offset = len(evidence)
        for statement in draft.statements:
            if statement.kind == "number" and statement.evidence_index is not None:
                statements.append(
                    statement.model_copy(
                        update={"evidence_index": statement.evidence_index + offset}
                    )
                )
            else:
                statements.append(statement)
        evidence.extend(draft.evidence)
        findings.extend(draft.findings)
        # A draft built before contexts existed pads with empty ones,
        # which trace plainly only — never a guessed family.
        contexts.extend(draft.contexts)
        contexts.extend([DisplayContext()] * (len(evidence) - len(contexts)))
        periods.extend(draft.periods)
        periods.extend([None] * (len(evidence) - len(periods)))
        for note in draft.required_notes:
            if note not in required_notes:
                required_notes.append(note)
    return CitedDraft(
        statements=statements,
        evidence=evidence,
        findings=findings,
        contexts=contexts,
        periods=periods,
        required_notes=tuple(required_notes),
    )


def draft_for_note(text: str) -> CitedDraft:
    """One plain (no-claim) statement, e.g. a "no result" note for the answer.

    Plain statements carry no number or finding claim, so verification
    passes them through unchanged — the note is part of the verified
    draft, never text appended to the answer after verification.
    """
    return CitedDraft(
        statements=[ExplanationStatement(kind="plain", text=text)],
        evidence=[],
        required_notes=(text,),
    )


def draft_for_metrics(language: str, results: list[MetricResult]) -> CitedDraft:
    """Per metric: a number claim plus citation when computed, plain when not."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    contexts: list[DisplayContext] = []
    periods: list[date | str | None] = []
    required_notes: list[str] = []
    for result in results:
        index = len(evidence)
        evidence.append(result.evidence)
        contexts.append(
            DisplayContext(
                metric_id=result.metric_id,
                unit=result.unit,
                metric_name=templates.metric_label("en", result.metric_id, result.name),
            )
        )
        periods.append(result.period_end)
        if result.status == "computed":
            statements.append(
                ExplanationStatement(
                    kind="number",
                    text=templates.metric_value_line(language, result),
                    value=result.evidence.result,
                    evidence_index=index,
                )
            )
            statements.append(
                ExplanationStatement(
                    kind="plain",
                    text=templates.metric_citation_line(language, result),
                )
            )
        else:
            unavailable = templates.metric_unavailable_line(language, result)
            statements.append(ExplanationStatement(kind="plain", text=unavailable))
            # Missing-data / applicability note must survive the LLM path.
            required_notes.append(unavailable)
    return CitedDraft(
        statements=statements,
        evidence=evidence,
        contexts=contexts,
        periods=periods,
        required_notes=tuple(required_notes),
    )


@dataclass(frozen=True)
class LineItemAnswer:
    """One reported line item resolved against verified Evidence inputs.

    ``value`` is the reported figure copied from a metric result's
    Evidence inputs for ``period_end``; ``source_result`` is that
    result, whose Evidence carries the provenance. Both are None when
    the line was not reported for the period checked — the answer
    then abstains, never derives the line from other lines.
    ``currency`` is the statement currency when a same-period result
    names it, else empty (the figure then shows without a currency).
    """

    item: LineItem
    value: Decimal | None
    period_end: date | None
    source_result: MetricResult | None
    currency: str = ""


def _line_item_evidence(answer: LineItemAnswer) -> Evidence:
    """Derived Evidence for one reported line, provenance copied across.

    The result is exactly the reported input value; the record is
    labelled provider-retrieved because the figure is the filing's,
    not calculated. The source concept tag travels when the Evidence
    inputs disclose it.
    """
    assert answer.source_result is not None  # only called for reported lines
    assert answer.value is not None
    source = answer.source_result.evidence
    if answer.item.key == "earnings_per_share":
        # The one derived figure: both verified inputs travel, the
        # formula is stated, and the record is system-calculated.
        return Evidence(
            source=source.source,
            filing_or_field=source.filing_or_field,
            formula="Net income / Shares outstanding",
            inputs={
                "current.net_income": source.inputs.get("current.net_income", ""),
                "current.shares_outstanding": source.inputs.get("current.shares_outstanding", ""),
                "current.earnings_per_share": str(answer.value),
            },
            timestamp=source.timestamp,
            version=source.version,
            result=str(answer.value),
            output_label="system_calculated",
        )
    inputs = {f"current.{answer.item.key}": str(answer.value)}
    concept = source.inputs.get(f"current.{answer.item.key}_source")
    if concept:
        inputs[f"current.{answer.item.key}_source"] = concept
    return Evidence(
        source=source.source,
        filing_or_field=source.filing_or_field,
        formula="reported value from the filing",
        inputs=inputs,
        timestamp=source.timestamp,
        version=source.version,
        result=str(answer.value),
        output_label="provider_retrieved",
    )


def draft_for_line_items(language: str, answers: list[LineItemAnswer]) -> CitedDraft:
    """Per line item: a number claim plus citation when reported, plain when not."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    contexts: list[DisplayContext] = []
    periods: list[date | str | None] = []
    required_notes: list[str] = []
    for answer in answers:
        if answer.value is None or answer.period_end is None or answer.source_result is None:
            unavailable = templates.line_item_unavailable_line(language, answer.item)
            statements.append(ExplanationStatement(kind="plain", text=unavailable))
            required_notes.append(unavailable)
            continue
        index = len(evidence)
        evidence.append(_line_item_evidence(answer))
        unit = answer.currency if answer.item.kind in ("money", "per_share") else ""
        contexts.append(
            DisplayContext(unit=unit, currency=answer.currency, metric_name=answer.item.label_en)
        )
        periods.append(answer.period_end)
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.line_item_value_line(
                    language, answer.item, answer.period_end, answer.value, answer.currency
                ),
                value=str(answer.value),
                evidence_index=index,
            )
        )
        statements.append(
            ExplanationStatement(
                kind="plain",
                text=templates.line_item_citation_line(
                    language, answer.source_result.evidence.source
                ),
            )
        )
    return CitedDraft(
        statements=statements,
        evidence=evidence,
        contexts=contexts,
        periods=periods,
        required_notes=tuple(required_notes),
    )


def draft_for_line_item_difference(
    language: str, first: LineItemAnswer, second: LineItemAnswer
) -> CitedDraft | None:
    """The verified gap between two reported lines of one period/filing.

    Deterministic arithmetic on the two reported values only, with
    both inputs in its Evidence record. Different periods or
    filings never produce a gap: the caller then shows the two
    figures alone rather than a misleading difference.
    """
    if (
        first.value is None
        or second.value is None
        or first.period_end is None
        or first.period_end != second.period_end
        or first.source_result is None
        or second.source_result is None
        or first.source_result.evidence.filing_or_field
        != second.source_result.evidence.filing_or_field
    ):
        return None
    difference = abs(first.value - second.value)
    source = first.source_result.evidence
    evidence = Evidence(
        source=source.source,
        filing_or_field=source.filing_or_field,
        formula=f"absolute difference between {first.item.key} and {second.item.key}",
        inputs={
            f"current.{first.item.key}": str(first.value),
            f"current.{second.item.key}": str(second.value),
        },
        timestamp=source.timestamp,
        version=source.version,
        result=str(difference),
        output_label="system_calculated",
    )
    currency = first.currency or second.currency
    return CitedDraft(
        statements=[
            ExplanationStatement(
                kind="number",
                text=templates.line_item_difference_line(
                    language, first.item, second.item, difference, currency
                ),
                value=str(difference),
                evidence_index=0,
            )
        ],
        evidence=[evidence],
        contexts=[
            DisplayContext(unit=currency, currency=currency, metric_name=first.item.label_en)
        ],
        periods=[first.period_end],
    )


def draft_for_definitions(language: str, results: list[MetricResult]) -> CitedDraft:
    """One definition line per metric, from its Evidence formula (no number claim)."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    contexts: list[DisplayContext] = []
    periods: list[date | str | None] = []
    for result in results:
        evidence.append(result.evidence)
        contexts.append(
            DisplayContext(
                metric_id=result.metric_id,
                unit=result.unit,
                metric_name=templates.metric_label("en", result.metric_id, result.name),
            )
        )
        periods.append(result.period_end)
        statements.append(
            ExplanationStatement(
                kind="plain",
                text=templates.definition_line(
                    language, result.name, result.metric_id, result.evidence.formula
                ),
            )
        )
    return CitedDraft(statements=statements, evidence=evidence, contexts=contexts, periods=periods)


def draft_for_findings(language: str, findings: list[RiskFinding]) -> CitedDraft:
    """One evaluative claim per finding, plus a number claim when its result is decimal."""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    contexts: list[DisplayContext] = []
    periods: list[date | str | None] = []
    for finding in findings:
        index = len(evidence)
        evidence.append(finding.evidence)
        contexts.append(DisplayContext(metric_name=finding.name))
        periods.append(finding.period_end)
        statements.append(
            ExplanationStatement(
                kind="evaluative",
                text=templates.finding_line(language, finding),
                finding_id=finding.finding_id,
                label=finding.label,
            )
        )
        if _is_decimal(finding.evidence.result):
            statements.append(
                ExplanationStatement(
                    kind="number",
                    text=templates.recorded_value_text(
                        language, format_plain_number(Decimal(finding.evidence.result))
                    ),
                    value=finding.evidence.result,
                    evidence_index=index,
                )
            )
    return CitedDraft(
        statements=statements,
        evidence=evidence,
        findings=list(findings),
        contexts=contexts,
        periods=periods,
    )


def _range_matches_peer_values(comparison: PeerMetricComparison) -> bool:
    """Return True when the stored range equals the min/max of the peer values."""
    values = [
        peer.value
        for peer in comparison.peer_values
        if peer.status == "comparable" and peer.value is not None
    ]
    if not values:
        return False
    return min(values) == comparison.peer_min and max(values) == comparison.peer_max


def draft_for_comparison(
    language: str,
    comparisons: list[PeerMetricComparison],
    target_results: dict[str, MetricResult],
) -> CitedDraft:
    """One cited line per compared metric: target value + peer median, both verified.

    The target value is checked against the target metric's Evidence and
    the peer median against the comparison Evidence (whose result is the
    median). The range is checked deterministically against the peer
    values first; a mismatch makes the metric not comparable.
    """
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    contexts: list[DisplayContext] = []
    periods: list[date | str | None] = []
    required_notes: list[str] = []
    for comparison in comparisons:
        target = target_results.get(comparison.metric_id)
        if (
            comparison.status != "comparable"
            or comparison.peer_median is None
            or target is None
            or target.status != "computed"
            or not _range_matches_peer_values(comparison)
        ):
            if comparison.status != "comparable":
                reason = comparison.reason
            elif target is None:
                reason = "no target value is available for this metric"
            elif target.status != "computed":
                reason = target.reason
            else:
                reason = "the peer range does not match the peer values"
            unavailable = templates.comparison_unavailable_text(
                language, comparison.name, comparison.metric_id, reason
            )
            statements.append(ExplanationStatement(kind="plain", text=unavailable))
            required_notes.append(unavailable)
            # Citation travels with the not-comparable line so the
            # comparison Evidence stays cited in the verified answer.
            statements.append(
                ExplanationStatement(
                    kind="plain",
                    text=templates.comparison_citation_line(language, comparison),
                )
            )
            evidence.append(comparison.evidence)
            contexts.append(
                DisplayContext(
                    metric_id=comparison.metric_id,
                    unit=target.unit if target is not None else "",
                    metric_name=templates.metric_label("en", comparison.metric_id, comparison.name),
                )
            )
            periods.append(target.period_end if target is not None else None)
            continue
        peer_context = DisplayContext(
            metric_id=comparison.metric_id,
            unit=target.unit,
            metric_name=templates.metric_label("en", comparison.metric_id, comparison.name),
        )
        target_index = len(evidence)
        evidence.append(target.evidence)
        contexts.append(peer_context)
        periods.append(target.period_end)
        comparison_index = len(evidence)
        evidence.append(comparison.evidence)
        contexts.append(peer_context)
        periods.append(target.period_end)
        min_index = len(evidence)
        evidence.append(_range_evidence(comparison, "minimum", comparison.peer_min))
        contexts.append(peer_context)
        periods.append(target.period_end)
        max_index = len(evidence)
        evidence.append(_range_evidence(comparison, "maximum", comparison.peer_max))
        contexts.append(peer_context)
        periods.append(target.period_end)
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.comparison_target_line(language, comparison, target),
                value=target.evidence.result,
                evidence_index=target_index,
            )
        )
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.comparison_median_line(language, comparison, target.unit),
                value=str(comparison.peer_median),
                evidence_index=comparison_index,
            )
        )
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.comparison_min_line(language, comparison, target.unit),
                value=str(comparison.peer_min),
                evidence_index=min_index,
            )
        )
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.comparison_max_line(language, comparison, target.unit),
                value=str(comparison.peer_max),
                evidence_index=max_index,
            )
        )
        gap_index = len(evidence)
        gap = (target.value or Decimal(0)) - comparison.peer_median
        evidence.append(
            Evidence(
                source=comparison.evidence.source,
                filing_or_field=comparison.evidence.filing_or_field,
                formula="target value - peer median",
                inputs={
                    "target_value": str(target.value),
                    "peer_median": str(comparison.peer_median),
                    "eligible_peer_count": str(
                        sum(
                            1
                            for peer in comparison.peer_values
                            if peer.status == "comparable" and peer.value is not None
                        )
                    ),
                    "excluded_peer_count": str(
                        sum(1 for peer in comparison.peer_values if peer.status != "comparable")
                    ),
                },
                timestamp=comparison.evidence.timestamp,
                version=comparison.evidence.version,
                result=str(gap),
                output_label="system_calculated",
            )
        )
        contexts.append(peer_context)
        periods.append(target.period_end)
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.comparison_gap_line(language, comparison, target),
                value=str(gap),
                evidence_index=gap_index,
            )
        )
        statements.append(
            ExplanationStatement(
                kind="plain",
                text=templates.comparison_citation_line(language, comparison),
            )
        )
        statements.append(
            ExplanationStatement(kind="plain", text=templates.comparison_cohort_line(language))
        )
    return CitedDraft(
        statements=statements,
        evidence=evidence,
        contexts=contexts,
        periods=periods,
        required_notes=tuple(required_notes),
    )


def _range_evidence(comparison: PeerMetricComparison, end: str, value: Decimal | None) -> Evidence:
    """Derived Evidence for one peer-range end, provenance copied across.

    Only called after `_range_matches_peer_values` has checked the end
    against the peer values, so the record supports exactly the figure
    shown. The peer values travel as inputs.
    """
    source = comparison.evidence
    return Evidence(
        source=source.source,
        filing_or_field=source.filing_or_field,
        formula=f"{end} of peer values",
        inputs={
            f"peer.{peer.company_id}.value": str(peer.value)
            for peer in comparison.peer_values
            if peer.status == "comparable" and peer.value is not None
        },
        timestamp=source.timestamp,
        version=source.version,
        result=str(value),
        output_label="system_calculated",
    )


def draft_for_value_workings(
    language: str, result: MetricResult, *, company_label: str = ""
) -> CitedDraft | None:
    """Company context + verified input figures behind one metric value.

    Each input is its own cited number statement copied from the
    metric Evidence inputs, so "120 / 1,000" is shown from evidence,
    never recalculated in text. Returns None when no inputs are frozen.
    """
    from app.modules.m8_assistant.domain.line_items import LINE_ITEMS

    by_key = {item.key: item for item in LINE_ITEMS}
    # Only the formula's own variables are workings; other frozen
    # inputs (cash flow lines beside a margin) are not shown.
    variables: set[str] = set()
    try:
        from app.core.config import load_domain_config

        for entry in load_domain_config("methodology_catalogue.yaml").get("formulas", []):
            if isinstance(entry, dict) and entry.get("id") == result.metric_id:
                variables = {str(v).removesuffix("_current") for v in entry.get("variables", [])}
    except Exception:
        variables = set()
    inputs: list[tuple[str, Decimal]] = []
    for key, raw in result.evidence.inputs.items():
        if not key.startswith("current."):
            continue
        name = key.removeprefix("current.")
        if name.endswith(("_source", "_duration", "_derivation")) or name == "share_price":
            continue
        if name not in by_key or (variables and name not in variables):
            continue
        try:
            inputs.append((name, Decimal(raw)))
        except InvalidOperation:
            continue
    if not inputs:
        return None
    order = {"net_income": 0, "revenue": 1, "operating_cash_flow": 0, "capital_expenditure": 1}
    inputs.sort(key=lambda pair: (order.get(pair[0], 9), pair[0]))
    inputs = inputs[:4]
    currency = result.unit if len(result.unit) == 3 and result.unit.isalpha() else ""
    statements: list[ExplanationStatement] = []
    evidence: list[Evidence] = []
    contexts: list[DisplayContext] = []
    periods: list[date | str | None] = []
    if company_label:
        statements.append(
            ExplanationStatement(
                kind="plain",
                text=templates.standalone_text(
                    "ur" if language in ("ur", "roman") else "en",
                    "value_company_context",
                    roman=language == "roman",
                ).format(company=company_label),
            )
        )
    for name, value in inputs:
        item = by_key[name]
        index = len(evidence)
        evidence.append(
            Evidence(
                source=result.evidence.source,
                filing_or_field=result.evidence.filing_or_field,
                formula="reported value from the filing",
                inputs={f"current.{name}": str(value)},
                timestamp=result.evidence.timestamp,
                version=result.evidence.version,
                result=str(value),
                output_label="provider_retrieved",
            )
        )
        contexts.append(DisplayContext(unit=currency, currency=currency, metric_name=item.label_en))
        periods.append(result.period_end)
        statements.append(
            ExplanationStatement(
                kind="number",
                text=templates.line_item_value_line(
                    "ur" if language == "roman" else language,
                    item,
                    result.period_end,
                    value,
                    currency,
                ),
                value=str(value),
                evidence_index=index,
            )
        )
    return CitedDraft(statements=statements, evidence=evidence, contexts=contexts, periods=periods)
