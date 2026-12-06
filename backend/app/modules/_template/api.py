"""Template module public Python facade. Other modules import only this file."""

from app.modules._template.domain.example_check import build_template_message
from app.modules._template.schemas import TemplateResult


def get_template_result() -> TemplateResult:
    """Return the template result via pure domain logic."""
    return TemplateResult(message=build_template_message())
