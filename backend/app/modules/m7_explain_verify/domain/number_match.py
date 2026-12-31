"""Compare a claimed number to an Evidence result (FR-11, M7-02).

Step 8 decision D29: Evidence results carry the full-precision computed
value while legacy stored figures were NUMERIC(20,6), so the two are compared
as values at the stored precision, not as strings. "0.12" and "0.120000"
are the same stored figure; anything further apart is a real mismatch.

Displayed plain forms trace the same way, deterministically: a span
such as ``67.8%``, ``≈ $19.3 billion``, ``1.22×`` or ``8 of 9`` is
supported only when it is exactly a canonical display form of the
evidence value in its unit/currency/metric context
(``app.core.plain_format.canonical_display_forms``) or the exact value
itself. ``12%`` for 0.12, ``≈ $19.4 billion`` for a 19.3-billion
figure, a percent or currency symbol invented for a bare value, the
right amount in the wrong currency, and any invented number do not
trace and block — formatting is allowed, changing the figure (or its
unit) is not.
"""

from decimal import Decimal, InvalidOperation

from app.core.decimal_precision import ROUNDING_MODE
from app.core.plain_format import DisplayContext, canonical_display_forms, normalize_display_form

STORED_PRECISION = Decimal("0.000001")


def values_match_at_stored_precision(claim_value: str, evidence_result: str) -> bool:
    """Return True when two decimal strings agree at legacy NUMERIC(20,6).

    Either side failing to parse as a Decimal is not a match — a
    free-text evidence result can never support a number claim.
    """
    try:
        claimed = Decimal(claim_value).quantize(STORED_PRECISION, rounding=ROUNDING_MODE)
        recorded = Decimal(evidence_result).quantize(STORED_PRECISION, rounding=ROUNDING_MODE)
    except InvalidOperation:
        return False
    return claimed == recorded


def displayed_form_traces(
    span: str, evidence_result: str, context: DisplayContext | None = None
) -> bool:
    """Return True when a displayed figure span traces to an evidence result.

    The span (from ``text_guard.displayed_number_spans``) must be the
    exact value at stored precision or exactly one canonical plain
    form of it in the given unit/currency/metric context. Without a
    context only the exact/plain form traces. A non-decimal evidence
    result traces nothing.
    """
    try:
        value = Decimal(evidence_result)
    except InvalidOperation:
        return False
    normalized = normalize_display_form(span)
    if normalized in canonical_display_forms(value, context):
        return True
    return values_match_at_stored_precision(normalized, evidence_result)


def canonical_forms_for_results(
    results: list[str], contexts: list[DisplayContext | None] | None = None
) -> frozenset[str]:
    """Union of canonical display forms for every decimal result given.

    `contexts` aligns by index with `results`; a missing or short list
    means those results have no unit context and trace plainly only.
    """
    forms: set[str] = set()
    for index, result in enumerate(results):
        try:
            value = Decimal(result)
        except InvalidOperation:
            continue
        context = contexts[index] if contexts is not None and index < len(contexts) else None
        forms.update(canonical_display_forms(value, context))
    return frozenset(forms)
