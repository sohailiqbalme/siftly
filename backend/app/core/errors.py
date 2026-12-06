"""One standard bilingual error response shape for the whole API (FR-24.1)."""

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Every error from the API uses this bilingual shape. Never leaks internals."""

    error: str
    message: str
    message_ur: str = ""
    request_id: str = "-"


DEFAULT_MESSAGES: dict[str, tuple[str, str]] = {
    "not_found": (
        "The requested resource was not found.",
        "مطلوبہ ریسورس نہیں ملا۔",
    ),
    "validation_error": (
        "The request input is invalid.",
        "درخواست کی معلومات درست نہیں ہیں۔",
    ),
    "http_error": (
        "The request could not be completed.",
        "درخواست مکمل نہیں ہو سکی۔",
    ),
    "internal_error": (
        "Something went wrong. Please try again.",
        "کچھ غلط ہو گیا ہے۔ براہ کرم دوبارہ کوشش کریں۔",
    ),
}


def error_response(
    error: str,
    message: str,
    message_ur: str = "",
    request_id: str = "-",
) -> ErrorResponse:
    """Build the standard bilingual error response."""
    return ErrorResponse(
        error=error,
        message=message,
        message_ur=message_ur,
        request_id=request_id,
    )


def standard_error_for_code(code: str, request_id: str = "-") -> ErrorResponse:
    """Build a standard error response from DEFAULT_MESSAGES with fallback text."""
    msg_en, msg_ur = DEFAULT_MESSAGES.get(code, DEFAULT_MESSAGES["http_error"])
    return error_response(
        error=code,
        message=msg_en,
        message_ur=msg_ur,
        request_id=request_id,
    )
