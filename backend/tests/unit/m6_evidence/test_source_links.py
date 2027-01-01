# m6_evidence — source-link resolution: the three evidence-link cases.
"""Verified explicit URL, accession with issuer metadata, and an
unresolvable reference that must show a locator + plain reason and
never a fabricated destination."""

from app.core.evidence_links import resolve_source_link
from app.modules.m6_evidence.domain.plain_labels import plain_label


def test_verified_explicit_url_resolves() -> None:
    url = "https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm"
    resolved, status, reason = resolve_source_link(
        provider="sec_edgar", filing_reference=url, issuer_id="320193"
    )
    assert resolved == url
    assert status == "verified_url"
    assert reason == ""


def test_accession_with_issuer_cik_resolves_to_filing_index() -> None:
    resolved, status, _reason = resolve_source_link(
        provider="sec_edgar", filing_reference="0000320193-24-000123", issuer_id="320193"
    )
    assert status == "filing_index"
    assert resolved.startswith("https://www.sec.gov/Archives/edgar/data/320193/")
    assert "000032019324000123" in resolved


def test_accession_without_issuer_is_unresolved_not_guessed() -> None:
    resolved, status, reason = resolve_source_link(
        provider="sec_edgar", filing_reference="0000320193-24-000123"
    )
    assert resolved == ""
    assert status == "unresolved"
    assert "issuer identifier" in reason


def test_synthetic_reference_is_locator_only() -> None:
    resolved, status, reason = resolve_source_link(
        provider="sec_edgar", filing_reference="accn-stmt-2024-1", issuer_id="1"
    )
    assert resolved == ""
    assert status == "unresolved"
    assert "locator" in reason


def test_unauthorised_host_url_is_rejected() -> None:
    resolved, status, reason = resolve_source_link(
        provider="sec_edgar",
        filing_reference="https://example.com/filing.htm",
        issuer_id="320193",
    )
    assert resolved == ""
    assert status == "unresolved"
    assert reason


def test_plain_labels_hide_machine_statuses() -> None:
    assert plain_label("not_available") == "Not available"
    assert "not enough reported data" in plain_label("insufficient_data")
    assert plain_label("triggered") == "Finding raised"
    assert plain_label("not_triggered") == "No finding raised"
    assert plain_label("True") == "Yes"
    assert plain_label("False") == "No"
