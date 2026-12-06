"""One test for the template module. New modules copy this shape."""

import pytest

from app.modules._template.api import get_template_result

pytestmark = pytest.mark.unit


def test_template_result() -> None:
    """The template module returns its example result."""
    result = get_template_result()
    assert result.message == "template ok"
