"""Template module HTTP router (/api/v1/template). Thin wrapper calling api.py."""

from fastapi import APIRouter

from app.modules._template.api import get_template_result
from app.modules._template.schemas import TemplateResult

router = APIRouter(prefix="/template", tags=["template"])


@router.get("", response_model=TemplateResult)
def read_template() -> TemplateResult:
    """Return the template module status."""
    return get_template_result()
