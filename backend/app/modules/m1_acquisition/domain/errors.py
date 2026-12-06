"""M1 acquisition domain error type."""


class AcquisitionDomainError(Exception):
    """Domain error mapped to the standard bilingual ErrorResponse."""

    def __init__(self, code: str, status_code: int) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code
