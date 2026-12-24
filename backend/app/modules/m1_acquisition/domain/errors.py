"""M1 acquisition domain error types."""


class AcquisitionDomainError(Exception):
    """Domain error mapped to the standard bilingual ErrorResponse."""

    def __init__(self, code: str, status_code: int) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class ProviderFetchError(Exception):
    """An outside data provider could not be fetched or parsed (FR-24).

    The message is deliberately safe to log and show in quality flags: it
    names the provider and a short reason only — never a URL, request body,
    response body, or API key. Callers fail closed on this error (price leg
    flagged PRICE_PROVIDER_UNAVAILABLE; macro indicator unavailable) instead
    of crashing ingestion or inventing a number.
    """

    def __init__(self, provider: str, reason: str, *, kind: str = "transient") -> None:
        super().__init__(f"{provider}: {reason}")
        self.provider = provider
        self.reason = reason
        # Machine-readable failure class for cache/quota policy (RM-05):
        # transient | rate_limited | authentication_failed |
        # quota_exhausted | invalid_response | oversized_response |
        # not_found. Never carries provider payload text.
        self.kind = kind
