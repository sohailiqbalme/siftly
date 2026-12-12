"""Verify a provider-returned listing identity against the requested one.

The name->MIC table lives in domain/exchange_identity.py (shared with
ingest identity resolution); this adapter helper fails closed when the
provider-reported exchange cannot be verified against the expected
MIC — a bar is never relabelled to the requested exchange.
"""

from app.modules.m1_acquisition.domain.errors import ProviderFetchError
from app.modules.m1_acquisition.domain.exchange_identity import normalize_exchange_to_mic

__all__ = ["normalize_exchange_to_mic", "verify_listing_identity"]


def verify_listing_identity(
    provider: str,
    *,
    expected_symbol: str,
    reported_symbol: object,
    expected_currency: str,
    reported_currency: object,
    expected_exchange_mic: str | None,
    reported_exchange: object,
    reported_mic: object = None,
) -> str | None:
    """Fail closed unless reported symbol/currency/exchange match expectations.

    Returns the verified exchange MIC (the expected one when the provider
    confirmed it, else the provider-reported one when no exchange was
    expected).
    """
    if not isinstance(reported_symbol, str) or (
        reported_symbol.strip().upper() != expected_symbol.strip().upper()
    ):
        raise ProviderFetchError(provider, "provider returned a different symbol than requested")
    if not isinstance(reported_currency, str) or (
        reported_currency.strip().upper() != expected_currency.strip().upper()
    ):
        raise ProviderFetchError(
            provider, "provider returned a missing or different currency than requested"
        )
    if expected_exchange_mic is None:
        return normalize_exchange_to_mic(reported_mic) or normalize_exchange_to_mic(
            reported_exchange
        )
    expected_mic = expected_exchange_mic.strip().upper()
    reported = normalize_exchange_to_mic(reported_mic) or normalize_exchange_to_mic(
        reported_exchange
    )
    if reported is None:
        raise ProviderFetchError(
            provider, "provider did not report a verifiable exchange for the listing"
        )
    if reported != expected_mic:
        raise ProviderFetchError(provider, "provider returned a different exchange than requested")
    return expected_mic
