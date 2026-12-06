"""Template module HTTP request/response schemas."""

from pydantic import BaseModel


class TemplateResult(BaseModel):
    """Example HTTP response shape. Replace with the module's real schemas."""

    message: str
