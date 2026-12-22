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
    "insufficient_data": (
        "The data needed for this check is not available.",
        "اس جانچ کے لیے درکار ڈیٹا دستیاب نہیں ہے۔",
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
    "unauthorized": (
        "Login is required to access this resource.",
        "اس ریسورس تک رسائی کے لیے لاگ ان ضروری ہے۔",
    ),
    "forbidden": (
        "You do not have permission to perform this action.",
        "آپ کو یہ عمل کرنے کی اجازت نہیں ہے۔",
    ),
    "invalid_credentials": (
        "Invalid email or password.",
        "ای میل یا پاس ورڈ درست نہیں ہے۔",
    ),
    "email_exists": (
        "An account with this email already exists.",
        "اس ای میل کے ساتھ اکاؤنٹ پہلے سے موجود ہے۔",
    ),
    "rate_limited": (
        "Too many attempts. Please wait and try again later.",
        "بہت زیادہ کوششیں کی گئیں۔ براہ کرم کچھ دیر بعد دوبارہ کوشش کریں۔",
    ),
    "invalid_api_key": (
        "The API key is invalid or has been revoked.",
        "API کلید غلط ہے یا منسوخ کر دی گئی ہے۔",
    ),
    "invalid_token": (
        "The verification or reset link is invalid or has expired.",
        "تصدیق یا ری سیٹ لنک غلط ہے یا اس کی مدت ختم ہو چکی ہے۔",
    ),
    "invalid_password": (
        "The current password is incorrect or the new password does not meet requirements.",
        "موجودہ پاس ورڈ غلط ہے یا نیا پاس ورڈ شرائط پر پورا نہیں اترتا۔",
    ),
    "confirmation_required": (
        "Explicit confirmation is required to delete your account.",
        "اپنا اکاؤنٹ حذف کرنے کے لیے واضح تصدیق ضروری ہے۔",
    ),
    "provider_unavailable": (
        "The external data provider is temporarily unavailable. Please try again later.",
        "بیرونی ڈیٹا فراہم کنندہ عارضی طور پر دستیاب نہیں ہے۔ براہ کرم بعد میں دوبارہ کوشش کریں۔",
    ),
    "payload_too_large": (
        "The request body is too large.",
        "درخواست کا حجم بہت بڑا ہے۔",
    ),
    "acquisition_failed": (
        "Company data could not be loaded cleanly.",
        "کمپنی کا ڈیٹا درست طریقے سے لوڈ نہیں ہو سکا۔",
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
