"""Template module API. Other modules import only this file.

Copy this folder to start a new module. Keep the same layout: api.py, models.py,
README.md, one test.
"""

from app.modules._template.models import TemplateResult


def get_template_result() -> TemplateResult:
    """Return the template result. Example only — replace with real work."""
    return TemplateResult(message="template ok")
