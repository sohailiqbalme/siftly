"""Domain exceptions for M2 canonical validation (FR-3, FR-24.1)."""


class ValidationDomainError(Exception):
    """Typed domain error raised by M2 validation workflows."""

    def __init__(self, code: str, status_code: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code
