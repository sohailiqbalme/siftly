"""Compare a claimed number to an Evidence result at stored precision (FR-11, M7-02).

Step 8 decision D29: Evidence results carry the full-precision computed
value while the stored figure is NUMERIC(20,6), so the two are compared
as values at the stored precision, not as strings. "0.12" and "0.120000"
are the same stored figure; anything further apart is a real mismatch.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

STORED_PRECISION = Decimal("0.000001")


def values_match_at_stored_precision(claim_value: str, evidence_result: str) -> bool:
    """Return True when two decimal strings agree at NUMERIC(20,6).

    Either side failing to parse as a Decimal is not a match — a
    free-text evidence result can never support a number claim.
    """
    try:
        claimed = Decimal(claim_value).quantize(STORED_PRECISION, rounding=ROUND_HALF_UP)
        recorded = Decimal(evidence_result).quantize(STORED_PRECISION, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return False
    return claimed == recorded
