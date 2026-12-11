"""UI and i18n invariants: key parity, universal wording, and no AI icons (FR-17, FR-18)."""

import json
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.invariant

REPO_ROOT = Path(__file__).resolve().parents[3]
I18N_DIR = REPO_ROOT / "packages" / "i18n" / "src"
BANNED_MARKET_PHRASES = (
    "us only",
    "us-listed",
    "us market only",
    "us equities only",
    "امریکی کمپنیوں",
)
FORBIDDEN_AI_ICON_PATTERN = re.compile(
    r"\b(Sparkle|Sparkles|Bot|Brain|MagicWand|Wand2?|Robot|AiBadge|AiIcon)\b"
)


def _flatten_keys(data: dict[str, object], prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in data.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys.update(_flatten_keys(value, full_key))
        else:
            keys.add(full_key)
    return keys


def test_i18n_en_and_ur_have_identical_keys_and_universal_wording() -> None:
    """Shared en.json and ur.json have matching keys and no US-only phrasing."""
    en_raw = (I18N_DIR / "en.json").read_text(encoding="utf-8")
    ur_raw = (I18N_DIR / "ur.json").read_text(encoding="utf-8")
    en_data = json.loads(en_raw)
    ur_data = json.loads(ur_raw)
    assert _flatten_keys(en_data) == _flatten_keys(ur_data)

    combined_lower = (en_raw + "\n" + ur_raw).lower()
    for phrase in BANNED_MARKET_PHRASES:
        assert phrase not in combined_lower, f"Banned US-only phrase found in i18n: {phrase}"


def test_frontend_and_mobile_contain_no_ai_icon_identifiers() -> None:
    """No AI character/sparkle/robot/brain icon identifiers appear in web or mobile UI (FR-18)."""
    ui_roots = [
        REPO_ROOT / "frontend" / "src",
        REPO_ROOT / "mobile" / "src",
        REPO_ROOT / "mobile" / "App.tsx",
    ]
    matches: list[str] = []
    for root in ui_roots:
        files = [root] if root.is_file() else sorted(root.rglob("*.ts*"))
        for file_path in files:
            if "test" in file_path.name.lower():
                continue
            text = file_path.read_text(encoding="utf-8")
            hit = FORBIDDEN_AI_ICON_PATTERN.search(text)
            if hit:
                matches.append(f"{file_path.relative_to(REPO_ROOT)}: {hit.group(0)}")
    assert not matches, "Forbidden AI icon references found:\n" + "\n".join(matches)


def test_frontend_and_mobile_never_store_tokens_in_browser_storage() -> None:
    """Tokens never touch localStorage/AsyncStorage (FR-19.10, FR-23.2).

    Device-only preferences (theme, language, watchlist, onboarding,
    learn progress — decision D87) may use localStorage, but only from
    the three named preference modules and only under the pinned
    preference keys below. Any other file, any AsyncStorage use, or any
    token/auth/session/password storage key fails this test.
    """
    allowed_local_storage_files = {
        "frontend/src/App.tsx",
        "frontend/src/features/learn/learnProgress.ts",
        "frontend/src/features/settings/preferences.ts",
    }
    allowed_preference_keys = {
        "siftly-theme",
        "siftly-language",
        "siftly-watchlist",
        "siftly-learn-progress",
        "siftly-voice-language",
        "siftly-experience",
        "siftly-onboarding-done",
    }
    allowed_session_storage_files = {"frontend/src/features/auth/AuthSplitScreen.tsx"}
    ui_roots = [
        REPO_ROOT / "frontend" / "src",
        REPO_ROOT / "mobile" / "src",
        REPO_ROOT / "mobile" / "App.tsx",
    ]
    hits: list[str] = []
    for root in ui_roots:
        files = [root] if root.is_file() else sorted(root.rglob("*.ts*"))
        for file_path in files:
            if "test" in file_path.name.lower():
                continue
            text = file_path.read_text(encoding="utf-8")
            relative = str(file_path.relative_to(REPO_ROOT))
            if "AsyncStorage" in text:
                hits.append(f"{relative}: AsyncStorage")
            if "localStorage" in text and relative not in allowed_local_storage_files:
                hits.append(f"{relative}: localStorage outside preference modules")
            if "sessionStorage" in text and relative not in allowed_session_storage_files:
                hits.append(f"{relative}: sessionStorage outside auth check-email")
            if relative in allowed_local_storage_files:
                keys = set(re.findall(r'"(siftly-[a-z-]+)"', text))
                unknown = keys - allowed_preference_keys
                if unknown:
                    hits.append(f"{relative}: unpinned storage keys {sorted(unknown)}")
            if re.search(
                r"(?:localStorage|sessionStorage)\.(?:setItem|getItem)\([^)]*"
                r"(?:token|auth|session|password)",
                text,
                re.IGNORECASE,
            ):
                hits.append(f"{relative}: credential-like storage key")
    assert not hits, f"Forbidden browser-storage usage found: {hits}"
