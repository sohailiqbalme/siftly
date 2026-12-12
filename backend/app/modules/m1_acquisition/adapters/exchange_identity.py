"""Verify a provider-returned listing identity against the requested one.

Providers report exchanges inconsistently (MIC code, full name, or short
name). This module normalizes the reported value to a MIC through a small
explicit alias table and fails closed when the reported exchange cannot be
verified against the expected MIC — a bar is never relabelled to the
requested exchange.
"""

from app.modules.m1_acquisition.domain.errors import ProviderFetchError

# Provider-reported exchange names -> ISO 10383 MIC. Only well-known venues
# are listed; anything else must arrive as a MIC code or it fails closed.
_EXCHANGE_NAME_TO_MIC: dict[str, str] = {
    "NASDAQ": "XNAS",
    "NASDAQ STOCK MARKET": "XNAS",
    "NASDAQ/NMS": "XNMS",
    "NYSE": "XNYS",
    "NEW YORK STOCK EXCHANGE": "XNYS",
    "NYSE ARCA": "ARCX",
    "NYSE AMERICAN": "XASE",
    "AMEX": "XASE",
    "CBOE": "XCBO",
    "CBOE BZX": "BATS",
    "BATS": "BATS",
    "IEX": "IEXG",
    "PSX": "XPAK",
    "PAKISTAN STOCK EXCHANGE": "XPAK",
    "LSE": "XLON",
    "LONDON STOCK EXCHANGE": "XLON",
    "TSX": "XTSE",
    "TORONTO STOCK EXCHANGE": "XTSE",
    "XETRA": "XETR",
    "FRANKFURT": "XFRA",
    "FRANKFURT STOCK EXCHANGE": "XFRA",
    "TSE": "XTKS",
    "TOKYO STOCK EXCHANGE": "XTKS",
    "HKEX": "XHKG",
    "HONG KONG STOCK EXCHANGE": "XHKG",
    "SSE": "XSHG",
    "SHANGHAI STOCK EXCHANGE": "XSHG",
    "SZSE": "XSHE",
    "SHENZHEN STOCK EXCHANGE": "XSHE",
}


def normalize_exchange_to_mic(reported: object) -> str | None:
    """Normalize a provider-reported exchange name/MIC to a MIC, or None."""
    if not isinstance(reported, str):
        return None
    clean = " ".join(reported.strip().upper().split())
    if not clean:
        return None
    if clean in _EXCHANGE_NAME_TO_MIC:
        return _EXCHANGE_NAME_TO_MIC[clean]
    # A bare 4-character alphabetic value is treated as a MIC code itself.
    if len(clean) == 4 and clean.isalpha():
        return clean
    return None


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
    confirmed it, else None when no exchange was expected).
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
