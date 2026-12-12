"""EdgarClient port: the filing-directory surface M1 domain logic needs.

Domain code depends on this protocol only; the concrete SecEdgarClient
adapter is wired in api.py/router.py (composition), never imported here.
"""

from typing import Protocol, runtime_checkable


@runtime_checkable
class EdgarClient(Protocol):
    """Replaceable SEC EDGAR filing client interface."""

    def fetch_company_directory(self) -> dict[str, object]:
        """Fetch the company directory mapping (ticker -> CIK/title)."""

    def fetch_submissions(self, cik: str) -> dict[str, object]:
        """Fetch filing history/metadata for a 10-digit CIK."""

    def fetch_company_facts(self, cik: str) -> dict[str, object]:
        """Fetch XBRL company-facts payload for a 10-digit CIK."""
