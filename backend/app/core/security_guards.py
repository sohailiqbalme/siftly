"""Outbound, file, redaction and minimization guards (Phase 10).

One job: the small deterministic checks that keep untrusted input
from becoming an outbound request, an unsafe file, a leaked secret
or an over-shared model payload. SSRF guard: only https URLs to
allowlisted public hosts, never credentials, loopback, private or
link-local addresses, or redirect-shaped tricks. File guard: type by
magic bytes plus a size cap, never by filename alone. Redaction:
secret-shaped values are masked before logs/errors. Minimization:
the payload builder for an external model keeps only verified
figures and the question — personal fields are dropped by allowlist,
so no personal data reaches a model (FR-23).
"""

from __future__ import annotations

import html
import ipaddress
import re
from urllib.parse import urlparse

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern, re.IGNORECASE), replacement)
    for pattern, replacement in (
        (r"\b(sk|gsk|AIza)[A-Za-z0-9_\-]{12,}\b", "[redacted]"),
        (r"\b(api[_-]?key|password|secret|token|authorization)\b\s*[:=]\s*\S+", r"\1=[redacted]"),
        (r"Bearer\s+[A-Za-z0-9._\-]+", "Bearer [redacted]"),
        (
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----",
            "[redacted]",
        ),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[redacted-email]"),
    )
)

# Fields an external model may ever receive: verified figures and the
# question. Everything else — user id, email, name, history, session —
# is dropped by allowlist, not by denylist.
_MODEL_PAYLOAD_FIELDS = frozenset(
    {"question", "evidence", "figures", "metric_id", "period", "language", "formula", "source"}
)
_PERSONAL_FIELDS = frozenset(
    {"user_id", "email", "name", "full_name", "phone", "address", "history", "session", "password"}
)

_FILE_MAGIC: dict[str, tuple[bytes, ...]] = {
    "pdf": (b"%PDF-",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpeg": (b"\xff\xd8\xff",),
    "zip": (b"PK\x03\x04",),
    "wav": (b"RIFF",),
    "mp3": (b"ID3", b"\xff\xfb"),
    "ogg": (b"OggS",),
    "webm": (b"\x1a\x45\xdf\xa3",),
}


def validate_outbound_url(url: str, *, allowed_hosts: frozenset[str]) -> str:
    """Return the URL when it is safe to fetch, else raise ValueError.

    Https only, host on the explicit allowlist, no credentials, no
    IP-literal private/loopback/link-local host, no fragment tricks.
    A URL from untrusted document text therefore cannot steer the
    server to an internal address (SSRF) or a new destination.
    """
    parsed = urlparse(url.strip())
    if parsed.scheme != "https":
        raise ValueError("outbound URL must use https")
    if parsed.username or parsed.password:
        raise ValueError("outbound URL must not carry credentials")
    host = (parsed.hostname or "").lower()
    if not host or host not in {h.lower() for h in allowed_hosts}:
        raise ValueError("outbound host is not allowlisted")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and (
        address.is_private or address.is_loopback or address.is_link_local or address.is_reserved
    ):
        raise ValueError("outbound URL points at a non-public address")
    if host in ("localhost",) or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError("outbound URL points at an internal host")
    return url.strip()


def validate_file_upload(
    data: bytes,
    *,
    allowed_types: frozenset[str],
    max_bytes: int,
) -> str:
    """Return the detected file type, or raise ValueError.

    Size is capped before inspection and type is decided by magic
    bytes, so a renamed executable or an oversized payload is
    rejected whatever its filename claims.
    """
    if not data:
        raise ValueError("file is empty")
    if len(data) > max_bytes:
        raise ValueError("file exceeds the size limit")
    for file_type, magics in _FILE_MAGIC.items():
        if any(data.startswith(magic) for magic in magics):
            if file_type not in allowed_types:
                raise ValueError(f"file type {file_type} is not allowed here")
            return file_type
    raise ValueError("file type could not be verified")


def redact_secrets(text: str) -> str:
    """Mask secret-shaped values and emails before logging/display."""
    redacted = text
    for pattern, replacement in _SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def safe_render_text(text: str) -> str:
    """Escape untrusted text for HTML contexts (XSS defence in depth).

    The web/mobile clients render answer text as text, never raw
    HTML; this is the server-side guarantee for any HTML surface
    (exports, emails) that interpolates untrusted strings.
    """
    return html.escape(text, quote=True)


def minimized_model_payload(payload: dict[str, object]) -> dict[str, object]:
    """Allowlist-filter a payload before any external model call.

    Only verified-figure fields and the question survive; personal
    fields are dropped even when a caller mistakenly includes them,
    and secret-shaped strings inside kept fields are redacted.
    """
    kept: dict[str, object] = {}
    for key, value in payload.items():
        if key in _PERSONAL_FIELDS or key not in _MODEL_PAYLOAD_FIELDS:
            continue
        kept[key] = redact_secrets(value) if isinstance(value, str) else value
    return kept
