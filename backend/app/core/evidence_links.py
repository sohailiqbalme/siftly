"""Deterministic evidence-link generation, validation and fallback.

One job: turn trusted filing metadata (CIK + accession + primary
document name from the provider feed) into an original-document link,
validate any evidence URL before it is shown, and decide the honest
fallback when a deep link fails. No URL is ever built from user text,
model text or a scraped page; no paywall is bypassed and no token or
credential is ever carried in a link (a URL with one is rejected, not
cleaned silently).
"""

import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlsplit

# Official publishers whose documents may be linked as evidence.
# Mirrors the frontend drawer allow-list; PSX is link-only here —
# nothing in this module fetches or scrapes any of these hosts.
AUTHORIZED_EVIDENCE_HOSTS = (
    "sec.gov",
    "psx.com.pk",
    "treasury.gov",
    "bls.gov",
    "bea.gov",
)

_ACCESSION_PATTERN = re.compile(r"^\d{10}-\d{2}-\d{6}$")
_PRIMARY_DOCUMENT_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_TOKEN_QUERY_KEYS = frozenset(
    {
        "token",
        "access_token",
        "api_key",
        "apikey",
        "key",
        "secret",
        "password",
        "auth",
        "session",
        "sig",
        "signature",
        "expires",
    }
)


@dataclass(frozen=True)
class EvidenceLink:
    """A generated original-document link plus its canonical fallback."""

    url: str
    fallback_url: str
    locator: str
    is_deep_link: bool


def build_sec_filing_link(
    *,
    cik: str,
    accession: str,
    primary_document: object,
    locator: str = "",
) -> EvidenceLink | None:
    """SEC Archives link from trusted feed metadata only.

    The primary document is used only when it is a plain safe file
    name; anything else (path separators, traversal, query strings,
    non-strings) falls back to the filing index page, which is also
    the canonical fallback if the deep link later fails. A malformed
    CIK or accession fails closed with None — no link is invented.
    """
    cik_text = cik.strip()
    accession_text = accession.strip()
    if not cik_text.isdigit() or not _ACCESSION_PATTERN.fullmatch(accession_text):
        return None
    base = (
        f"https://www.sec.gov/Archives/edgar/data/{int(cik_text)}/{accession_text.replace('-', '')}"
    )
    fallback_url = f"{base}/{accession_text}-index.html"
    if isinstance(primary_document, str) and _PRIMARY_DOCUMENT_PATTERN.fullmatch(
        primary_document.strip()
    ):
        return EvidenceLink(
            url=f"{base}/{primary_document.strip()}",
            fallback_url=fallback_url,
            locator=locator.strip(),
            is_deep_link=True,
        )
    return EvidenceLink(
        url=fallback_url,
        fallback_url=fallback_url,
        locator=locator.strip(),
        is_deep_link=False,
    )


def validate_evidence_url(url: str, *, expected_accession: str | None = None) -> list[str]:
    """Problems with an evidence URL; empty list means safe to show.

    Checks protocol, destination host, embedded credentials, token-like
    query parameters (token leak) and, when the filing identity is
    known, that the path really names that accession (document
    identity). Redirect/section/supporting-content checks need a live
    response and live in classify_link_response / the link audit.
    """
    problems: list[str] = []
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return ["unparseable_url"]
    if parsed.scheme != "https":
        problems.append("not_https")
    host = (parsed.hostname or "").lower()
    if not any(host == d or host.endswith(f".{d}") for d in AUTHORIZED_EVIDENCE_HOSTS):
        problems.append("unauthorized_host")
    if parsed.username or parsed.password:
        problems.append("embedded_credentials")
    query_keys = {key.lower() for key, _ in parse_qsl(parsed.query, keep_blank_values=True)}
    if query_keys & _TOKEN_QUERY_KEYS:
        problems.append("token_in_url")
    if expected_accession:
        nodash = expected_accession.replace("-", "")
        if nodash not in parsed.path.replace("-", ""):
            problems.append("document_identity_mismatch")
    return problems


def classify_link_response(
    *,
    original_url: str,
    status_code: int | None,
    final_url: str | None = None,
    expected_accession: str | None = None,
    locator_found: bool | None = None,
) -> str:
    """Label one link-audit response; never a bypass instruction.

    401/403 is ``access_restricted`` (show the canonical document and
    locator, do not try to get around the restriction), 429/5xx and
    timeouts (status None) are ``provider_outage``, a redirect that
    leaves the authorised hosts or loses the accession identity is
    ``identity_mismatch``, and a fetched document that does not contain
    the verified locator is ``content_mismatch``.
    """
    if status_code is None or status_code == 429 or status_code >= 500:
        return "provider_outage"
    if status_code in (401, 403):
        return "access_restricted"
    if status_code >= 400:
        return "broken"
    if final_url and final_url != original_url:
        if validate_evidence_url(final_url, expected_accession=expected_accession):
            return "identity_mismatch"
        if locator_found is False:
            return "content_mismatch"
        return "redirected_ok"
    if locator_found is False:
        return "content_mismatch"
    return "ok"


def fallback_for(link: EvidenceLink, classification: str) -> dict[str, str]:
    """What to show the user for a classified link.

    A working deep link is shown as-is. Anything else shows the
    canonical document (filing index) plus the verified locator text,
    with an access/outage label key for the UI to localise — never a
    guessed section link and never a paywall bypass.
    """
    if classification in ("ok", "redirected_ok"):
        return {"url": link.url, "locator": link.locator, "label": "open_original"}
    label = {
        "access_restricted": "access_restricted_canonical_only",
        "provider_outage": "provider_unavailable_canonical_only",
    }.get(classification, "deep_link_failed_canonical_only")
    return {"url": link.fallback_url, "locator": link.locator, "label": label}


def resolve_source_link(
    *, provider: str, filing_reference: str, issuer_id: str = ""
) -> tuple[str, str, str]:
    """Resolve one stored filing reference to a permitted source link.

    Returns ``(url, link_status, link_reason)``. Three cases:
    a verified explicit https URL on an authorised host; an SEC
    accession resolved through the issuer's own CIK to the filing
    index (the accession prefix is the filer's, never assumed to be
    the issuer); and an unresolvable/restricted reference, which
    returns no URL and a human-readable reason with the locator kept
    by the caller. Synthetic references never become links.
    """
    reference = filing_reference.strip()
    if reference.startswith("https://"):
        problems = validate_evidence_url(reference)
        if not problems:
            return reference, "verified_url", ""
        return (
            "",
            "unresolved",
            ("the stored source address is not on a permitted publisher site, so no link is shown"),
        )
    cik_digits = "".join(ch for ch in issuer_id if ch.isdigit())
    if _ACCESSION_PATTERN.fullmatch(reference):
        if not cik_digits:
            return (
                "",
                "unresolved",
                (
                    "the issuer identifier needed to resolve this filing "
                    "reference is not stored, so no link is shown"
                ),
            )
        link = build_sec_filing_link(cik=cik_digits, accession=reference, primary_document=None)
        if link is not None:
            return link.url, "filing_index", ""
    return (
        "",
        "unresolved",
        (
            "this filing reference does not resolve to a permitted source "
            "link, so the locator is shown without a link"
        ),
    )
