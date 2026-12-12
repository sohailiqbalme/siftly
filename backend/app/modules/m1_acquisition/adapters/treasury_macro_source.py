"""US Treasury daily par yield curve macro adapter (no key required).

Parses the official daily par yield curve feed: 2-year and 10-year yields
plus the derived 10Y-2Y spread. Both published shapes are accepted — the XML
feed (``NEW_DATE`` / ``BC_2YEAR`` / ``BC_10YEAR`` entries) and the HTML table
view configured in config/providers.yaml (``dailyTextView``) — so the adapter
works whichever official URL is configured. Attribution: U.S. Department of
the Treasury, Daily Treasury Par Yield Curve Rates (see adapters/README.md).
"""

import time
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from html.parser import HTMLParser
from xml.etree import ElementTree

import httpx

from app.contracts.macro import MacroIndicator, MacroSnapshot
from app.modules.m1_acquisition.adapters.payload_parsing import (
    format_decimal,
    parse_decimal,
    require_ok_status,
)
from app.modules.m1_acquisition.adapters.provider_http import ProviderHttpClient
from app.modules.m1_acquisition.domain.errors import ProviderFetchError
from app.modules.m1_acquisition.domain.macro_port import TREASURY_INDICATOR_IDS

SOURCE_NAME = "US Treasury"
_PROVIDER = "treasury"


class _TableParser(HTMLParser):
    """Collect table rows (list of cell texts) from the HTML yield view."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append("".join(self._cell).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None


def _local_name(tag: str) -> str:
    """Strip XML namespace from a tag name."""
    return tag.rsplit("}", 1)[-1]


def _parse_xml_entries(content: bytes) -> list[tuple[date, Decimal, Decimal]]:
    """Parse (date, 2y, 10y) entries from the Treasury XML feed."""
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError:
        return []
    entries: list[tuple[date, Decimal, Decimal]] = []
    for element in root.iter():
        if _local_name(element.tag) != "entry":
            continue
        fields: dict[str, str] = {}
        for child in element.iter():
            name = _local_name(child.tag)
            if name in ("NEW_DATE", "BC_2YEAR", "BC_10YEAR") and child.text:
                fields[name] = child.text.strip()
        if not {"NEW_DATE", "BC_2YEAR", "BC_10YEAR"} <= fields.keys():
            continue
        try:
            observed = date.fromisoformat(fields["NEW_DATE"][:10])
        except ValueError:
            continue
        entries.append(
            (
                observed,
                parse_decimal(_PROVIDER, fields["BC_2YEAR"], "BC_2YEAR"),
                parse_decimal(_PROVIDER, fields["BC_10YEAR"], "BC_10YEAR"),
            )
        )
    return entries


def _parse_html_entries(content: bytes) -> list[tuple[date, Decimal, Decimal]]:
    """Parse (date, 2y, 10y) entries from the Treasury HTML table view."""
    parser = _TableParser()
    try:
        parser.feed(content.decode("utf-8", errors="replace"))
    except Exception:  # malformed HTML must fail closed, not crash
        return []
    header: list[str] | None = None
    entries: list[tuple[date, Decimal, Decimal]] = []
    for row in parser.rows:
        lowered = [cell.strip().lower() for cell in row]
        if "2 yr" in lowered and "10 yr" in lowered:
            header = lowered
            continue
        if header is None or len(row) != len(header):
            continue
        try:
            observed = datetime.strptime(row[0].strip(), "%m/%d/%Y").date()
        except ValueError:
            continue
        two_year = row[header.index("2 yr")].strip()
        ten_year = row[header.index("10 yr")].strip()
        if not two_year or not ten_year or two_year.upper() == "N/A" or ten_year.upper() == "N/A":
            continue
        entries.append(
            (
                observed,
                parse_decimal(_PROVIDER, two_year, "2 Yr"),
                parse_decimal(_PROVIDER, ten_year, "10 Yr"),
            )
        )
    return entries


class TreasuryMacroSource:
    """Treasury daily par yield curve behind the MacroDataSource port."""

    def __init__(
        self,
        *,
        yield_curve_url: str,
        timeout_seconds: float = 10.0,
        max_retries: int = 1,
        http_client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._url_template = yield_curve_url
        self._http = ProviderHttpClient(
            _PROVIDER,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            http_client=http_client,
            sleep_fn=sleep_fn,
            clock_fn=clock_fn,
        )

    @property
    def source_name(self) -> str:
        """Publishing agency name shown to users."""
        return SOURCE_NAME

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        """Canonical ids owned by this source."""
        return TREASURY_INDICATOR_IDS

    def close(self) -> None:
        """Close the underlying HTTP client if owned."""
        self._http.close()

    def _fetch_entries(self, month: str) -> list[tuple[date, Decimal, Decimal]]:
        url = self._url_template.replace("{month}", month)
        response = self._http.get(url)
        require_ok_status(_PROVIDER, response)
        entries = _parse_xml_entries(response.content)
        if not entries:
            entries = _parse_html_entries(response.content)
        return entries

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        """Latest 2Y/10Y par yields and their derived spread."""
        month = f"{retrieved_at.year:04d}{retrieved_at.month:02d}"
        entries = self._fetch_entries(month)
        if not entries:
            # Early in a month (or a holiday stretch) the current month can
            # be empty; fall back to the previous month once.
            year, mon = retrieved_at.year, retrieved_at.month - 1
            if mon == 0:
                year, mon = year - 1, 12
            entries = self._fetch_entries(f"{year:04d}{mon:02d}")
        if not entries:
            raise ProviderFetchError(_PROVIDER, "no yield curve entries returned")
        observed, two_year, ten_year = max(entries, key=lambda entry: entry[0])
        spread = ten_year - two_year

        def indicator(
            indicator_id: str, value: Decimal, unit: str, derived: bool
        ) -> MacroIndicator:
            return MacroIndicator(
                id=indicator_id,
                source=SOURCE_NAME,
                value=format_decimal(value),
                unit=unit,
                period=observed.isoformat(),
                observed_on=observed,
                retrieved_at=retrieved_at,
                derived=derived,
            )

        return MacroSnapshot(
            indicators=[
                indicator("treasury_2y", two_year, "percent", False),
                indicator("treasury_10y", ten_year, "percent", False),
                indicator("treasury_10y_2y_spread", spread, "percentage_points", True),
            ],
            unavailable=[],
        )
