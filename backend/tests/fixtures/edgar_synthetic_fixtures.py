"""Clearly-labelled synthetic SEC EDGAR JSON fixtures for offline M1 tests (no live internet)."""

SYNTHETIC_DIRECTORY_PAYLOAD: dict[str, object] = {
    "0": {"cik_str": 1, "ticker": "TEST", "title": "Test Synthetic Tech Corp"},
    "1": {"cik_str": 2, "ticker": "TSTB", "title": "Test Synthetic Bank Corp"},
    "2": {"cik_str": 3, "ticker": "TSTC", "title": "Test Synthetic Industrial Corp"},
}


def make_synthetic_submissions(
    *,
    name: str,
    sic_description: str,
    fiscal_year_end: str,
    recent_filings: list[tuple[str, str, str, str]],
) -> dict[str, object]:
    """Build a synthetic SEC submissions/CIK*.json payload."""
    return {
        "name": name,
        "sicDescription": sic_description,
        "fiscalYearEnd": fiscal_year_end,
        "filings": {
            "recent": {
                "form": [item[0] for item in recent_filings],
                "filingDate": [item[1] for item in recent_filings],
                "reportDate": [item[2] for item in recent_filings],
                "accessionNumber": [item[3] for item in recent_filings],
            }
        },
    }


def make_synthetic_company_facts(
    *,
    revenue_facts: list[tuple[str, str, str]],
    net_income_facts: list[tuple[str, str, str]],
    assets_facts: list[tuple[str, str, str]],
    equity_facts: list[tuple[str, str, str]],
    ocf_facts: list[tuple[str, str, str]],
) -> dict[str, object]:
    """Build a synthetic SEC XBRL companyfacts JSON payload (values passed as Decimal strings)."""

    def _units(items: list[tuple[str, str, str]]) -> dict[str, object]:
        return {
            "units": {
                "USD": [
                    {"accn": accn, "end": end_date, "val": val} for accn, end_date, val in items
                ]
            }
        }

    return {
        "facts": {
            "us-gaap": {
                "Revenues": _units(revenue_facts),
                "NetIncomeLoss": _units(net_income_facts),
                "Assets": _units(assets_facts),
                "StockholdersEquity": _units(equity_facts),
                "NetCashProvidedByUsedInOperatingActivities": _units(ocf_facts),
            }
        }
    }
