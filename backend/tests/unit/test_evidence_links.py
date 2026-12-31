"""Deterministic evidence links: generation, validation, fallback (P03-036/037/042)."""

from app.core.evidence_links import (
    build_sec_filing_link,
    classify_link_response,
    fallback_for,
    validate_evidence_url,
)

ACCESSION = "0000320193-24-000123"


def test_deep_link_from_trusted_metadata_only() -> None:
    link = build_sec_filing_link(
        cik="0000320193",
        accession=ACCESSION,
        primary_document="aapl-20240928.htm",
        locator="Consolidated Statements of Operations",
    )
    assert link is not None
    assert link.url == (
        "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm"
    )
    assert link.fallback_url.endswith(f"/{ACCESSION}-index.html")
    assert link.is_deep_link is True
    assert validate_evidence_url(link.url, expected_accession=ACCESSION) == []


def test_unsafe_primary_document_falls_back_to_index() -> None:
    for bad in ("../secret.htm", "a/b.htm", "doc.htm?token=x", "", None, 42):
        link = build_sec_filing_link(cik="320193", accession=ACCESSION, primary_document=bad)
        assert link is not None
        assert link.url == link.fallback_url
        assert link.is_deep_link is False


def test_malformed_identity_fails_closed() -> None:
    assert build_sec_filing_link(cik="AAPL", accession=ACCESSION, primary_document="x.htm") is None
    assert (
        build_sec_filing_link(cik="320193", accession="not-an-accession", primary_document="x.htm")
        is None
    )


def test_validation_rejects_protocol_host_credentials_tokens_identity() -> None:
    assert "not_https" in validate_evidence_url("http://www.sec.gov/Archives/x.htm")
    assert "unauthorized_host" in validate_evidence_url("https://sec.gov.evil.example/x")
    assert "unauthorized_host" in validate_evidence_url("https://evilsec.gov/x")
    assert "embedded_credentials" in validate_evidence_url("https://user:pass@www.sec.gov/x")
    assert "token_in_url" in validate_evidence_url("https://www.sec.gov/x?access_token=abc")
    assert "document_identity_mismatch" in validate_evidence_url(
        "https://www.sec.gov/Archives/edgar/data/1/999999999999999999/x.htm",
        expected_accession=ACCESSION,
    )


def test_classification_and_fallback_never_bypass() -> None:
    link = build_sec_filing_link(
        cik="320193", accession=ACCESSION, primary_document="doc.htm", locator="Item 8"
    )
    assert link is not None
    cases = [
        (200, link.url, True, "ok", link.url, "open_original"),
        (
            403,
            link.url,
            None,
            "access_restricted",
            link.fallback_url,
            "access_restricted_canonical_only",
        ),
        (
            503,
            None,
            None,
            "provider_outage",
            link.fallback_url,
            "provider_unavailable_canonical_only",
        ),
        (
            None,
            None,
            None,
            "provider_outage",
            link.fallback_url,
            "provider_unavailable_canonical_only",
        ),
        (404, link.url, None, "broken", link.fallback_url, "deep_link_failed_canonical_only"),
        (
            200,
            "https://evil.example/doc.htm",
            None,
            "identity_mismatch",
            link.fallback_url,
            "deep_link_failed_canonical_only",
        ),
        (
            200,
            link.url,
            False,
            "content_mismatch",
            link.fallback_url,
            "deep_link_failed_canonical_only",
        ),
    ]
    for status, final, locator_found, label, shown_url, shown_label in cases:
        result = classify_link_response(
            original_url=link.url,
            status_code=status,
            final_url=final,
            expected_accession=ACCESSION,
            locator_found=locator_found,
        )
        assert result == label
        shown = fallback_for(link, result)
        assert shown == {"url": shown_url, "locator": "Item 8", "label": shown_label}
