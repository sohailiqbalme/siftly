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


def validate_outbound_url(
    url: str,
    *,
    allowed_hosts: frozenset[str],
    allow_loopback_http: bool = False,
) -> str:
    """Return the URL when it is safe to fetch, else raise ValueError.

    Https only, host on the explicit allowlist, no credentials, no
    IP-literal private/loopback/link-local host, no fragment, no
    non-standard port, no whitespace/backslash/percent-encoded host
    tricks. A URL from untrusted document text therefore cannot steer
    the server to an internal address (SSRF) or a new destination.
    The one exception is an explicitly configured local model server:
    ``allow_loopback_http`` permits plain http only to a loopback host
    that is itself on the allowlist. DNS rebinding by an allowlisted
    public host is out of scope here: hosts are pinned by name in code
    (never taken from document text), and redirects are re-validated
    by the calling client before any follow.
    """
    candidate = url.strip()
    if not candidate or any(ord(char) <= 32 for char in candidate) or "\\" in candidate:
        raise ValueError("outbound URL is malformed")
    parsed = urlparse(candidate)
    host = (parsed.hostname or "").lower()
    if not host or "%" in host or host.endswith("."):
        raise ValueError("outbound host is not allowlisted")
    if host not in {h.lower() for h in allowed_hosts}:
        raise ValueError("outbound host is not allowlisted")
    if parsed.username or parsed.password:
        raise ValueError("outbound URL must not carry credentials")
    if parsed.fragment:
        raise ValueError("outbound URL must not carry a fragment")
    try:
        port = parsed.port
    except ValueError:
        raise ValueError("outbound URL has an invalid port") from None
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    loopback = host == "localhost" or (address is not None and address.is_loopback)
    if parsed.scheme == "http" and allow_loopback_http and loopback:
        return candidate
    if parsed.scheme != "https":
        raise ValueError("outbound URL must use https")
    if port is not None and port != 443:
        raise ValueError("outbound URL must use the standard https port")
    if address is not None and (
        address.is_private or address.is_loopback or address.is_link_local or address.is_reserved
    ):
        raise ValueError("outbound URL points at a non-public address")
    if host in ("localhost",) or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError("outbound URL points at an internal host")
    return candidate


def outbound_host(url: str) -> str:
    """Lowercase host of a URL, or '' when it has none (for pinning)."""
    return (urlparse(url.strip()).hostname or "").lower()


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
            # Truncated/polyglot guard: container trailer must exist.
            trailer_ok = {
                "pdf": b"%%EOF" in data[-1024:],
                "png": b"IEND" in data[-64:],
                "jpeg": data.rstrip().endswith(b"\xff\xd9"),
                "zip": b"PK\x05\x06" in data[-66000:],
            }.get(file_type, True)
            if not trailer_ok:
                raise ValueError(f"file type {file_type} is truncated or malformed")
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
