"""One standard error response shape for the whole API."""

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Every error from the API looks like this. Nothing else is sent."""

    error: str
    message: str
    request_id: str = "-"


def error_response(error: str, message: str, request_id: str = "-") -> ErrorResponse:
    """Build the standard error response."""
    return ErrorResponse(error=error, message=message, request_id=request_id)
