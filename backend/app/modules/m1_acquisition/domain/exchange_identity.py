"""Exchange name <-> MIC identity table (ISO 10383).

Providers and filing directories report exchanges inconsistently (MIC
code, full name, or short name). This module normalizes a reported
value to a MIC through a small explicit alias table, and names a MIC
back for display/storage. Anything not in the table and not already a
bare MIC code normalizes to None — callers fail closed rather than
guess an exchange (a listing is never relabelled to an assumed venue).
"""

# Reported exchange names -> ISO 10383 MIC. Only well-known venues are
# listed; anything else must arrive as a MIC code or it fails closed.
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

# Canonical display name per MIC, for exchange rows created from a MIC
# alone. A MIC absent here is stored under its own code — never under
# an invented venue name.
_MIC_TO_EXCHANGE_NAME: dict[str, str] = {
    "XNAS": "NASDAQ",
    "XNMS": "NASDAQ/NMS",
    "XNYS": "NYSE",
    "ARCX": "NYSE Arca",
    "XASE": "NYSE American",
    "XCBO": "Cboe",
    "BATS": "Cboe BZX",
    "IEXG": "IEX",
    "XPAK": "Pakistan Stock Exchange",
    "XLON": "London Stock Exchange",
    "XTSE": "Toronto Stock Exchange",
    "XETR": "Xetra",
    "XFRA": "Frankfurt Stock Exchange",
    "XTKS": "Tokyo Stock Exchange",
    "XHKG": "Hong Kong Stock Exchange",
    "XSHG": "Shanghai Stock Exchange",
    "XSHE": "Shenzhen Stock Exchange",
}


def normalize_exchange_to_mic(reported: object) -> str | None:
    """Normalize a reported exchange name/MIC to a MIC, or None."""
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


def exchange_name_for_mic(mic: str) -> str:
    """Display name for a MIC; the code itself when no name is known."""
    clean = mic.strip().upper()
    return _MIC_TO_EXCHANGE_NAME.get(clean, clean)
