"""Localized plain-language errors EN/UR (P03-046).

Every backend standard error code carries a plain English and Urdu
message, and the shared i18n bundles carry the same codes so a
client-generated error never falls back to a raw code or English only.
No message may carry an internal label or a stack/debug fragment.
"""

import json
import re
from pathlib import Path

import pytest

from app.core.errors import DEFAULT_MESSAGES, standard_error_for_code

pytestmark = pytest.mark.invariant

REPO_ROOT = Path(__file__).resolve().parents[3]
INTERNAL = re.compile(r"\b(?:MET|RULE|FR|RM|AUD)-\d+\b|Traceback|stack trace", re.IGNORECASE)


def test_every_backend_error_code_is_bilingual_and_plain() -> None:
    assert DEFAULT_MESSAGES
    for code, (message_en, message_ur) in DEFAULT_MESSAGES.items():
        assert message_en.strip(), code
        assert message_ur.strip(), code
        assert not INTERNAL.search(message_en), code
        response = standard_error_for_code(code, request_id="req-test")
        assert response.message == message_en
        assert response.message_ur == message_ur
        assert response.request_id == "req-test"


def test_i18n_bundles_cover_backend_and_client_error_codes() -> None:
    bundles = {
        lang: json.loads(
            (REPO_ROOT / f"packages/i18n/src/{lang}.json").read_text(encoding="utf-8")
        )["apiErrors"]
        for lang in ("en", "ur")
    }
    assert set(bundles["en"]) == set(bundles["ur"])
    for code in DEFAULT_MESSAGES:
        assert bundles["en"][code].strip(), f"en apiErrors.{code}"
        assert bundles["ur"][code].strip(), f"ur apiErrors.{code}"
    for code in ("invalid_response", "network_error", "timeout", "not_available"):
        assert code in bundles["en"] and code in bundles["ur"]
