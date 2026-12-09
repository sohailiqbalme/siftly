# m7_explain_verify — typed domain error raised by M7 explanation workflows (FR-24.1).


class ExplainDomainError(Exception):
    """Typed domain error raised by M7 explanation workflows (FR-24.1)."""

    def __init__(self, code: str, status_code: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code
