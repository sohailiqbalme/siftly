"""Filing-event evidence contract (OBS-001, night run T5).

Dated, deterministic observations read from filing-feed fields only
(form, filing date, report date, accession number, 8-K items, primary
document). An observation is evidence, not advice: there is no score,
no ranking and no prediction anywhere in this contract. Supervisor
approval for the observation is still pending (TODO(supervisor), D102);
it is not one of the 8 SRS risk rules and never enters the M4 engine.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.contracts.value_types import STRICT_FROZEN_CONFIG, UtcDatetime

FilingEventKind = Literal[
    "late_filing_notice",
    "auditor_change",
    "non_reliance_restatement",
]

FilingEventCheckStatus = Literal["events_found", "none_found", "not_available"]


class FilingEvent(BaseModel):
    """One dated filing event with its filing link (feed fields only)."""

    model_config = STRICT_FROZEN_CONFIG

    event_id: str = Field(min_length=1, description="Accession number + kind, stable per filing.")
    company_id: str = Field(min_length=1)
    kind: FilingEventKind
    form: str = Field(min_length=1, description="Feed form value, e.g. NT 10-K or 8-K.")
    item: str | None = Field(
        default=None,
        description="8-K item from the feed items field, e.g. 4.01; null for NT forms.",
    )
    filing_date: date
    report_date: date | None = Field(
        default=None, description="Feed reportDate when present and parseable; never guessed."
    )
    accession_number: str = Field(min_length=1)
    filing_url: str = Field(min_length=1, description="SEC Archives link to the filing document.")
    source: str = Field(min_length=1, description="Source label, e.g. SEC_EDGAR.")
    contract_version: str = Field(default="1.0.0", min_length=1)

    @model_validator(mode="after")
    def _check_link_and_item(self) -> "FilingEvent":
        """Fail closed: only SEC Archives links; item matches the kind."""
        if not self.filing_url.startswith("https://www.sec.gov/Archives/edgar/data/"):
            raise ValueError("filing_url must be an SEC Archives https link")
        expected_item = {
            "late_filing_notice": None,
            "auditor_change": "4.01",
            "non_reliance_restatement": "4.02",
        }[self.kind]
        if self.item != expected_item:
            raise ValueError(f"item {self.item!r} does not match kind {self.kind!r}")
        return self


class FilingEventCheck(BaseModel):
    """Result of checking one company's filing feed for OBS-001 events.

    ``none_found`` always carries the checked date range, so the honest
    reading is "none found in the data checked" — never "no problems".
    ``not_available`` means the feed was never checked or could not be
    read; it carries no events and no range, so it can never be read as
    a clean result.
    """

    model_config = STRICT_FROZEN_CONFIG

    check_id: str | None = Field(
        default=None, description="Stored check id; null when never checked."
    )
    company_id: str = Field(min_length=1)
    observation_id: str = Field(min_length=1, description="Observation catalogue id, e.g. OBS-001.")
    observation_version: str = Field(
        min_length=1, description="Config version the check ran under."
    )
    status: FilingEventCheckStatus
    checked_from: date | None = Field(
        default=None, description="Earliest filing date in the feed rows checked."
    )
    checked_to: date | None = Field(
        default=None, description="Latest filing date in the feed rows checked."
    )
    checked_at: UtcDatetime | None = Field(
        default=None, description="When the feed was read (UTC); null when never checked."
    )
    source: str = Field(min_length=1)
    events: list[FilingEvent] = Field(default_factory=list)
    contract_version: str = Field(default="1.0.0", min_length=1)

    @model_validator(mode="after")
    def _check_status_shape(self) -> "FilingEventCheck":
        """Each status has exactly one honest shape; anything else fails."""
        if self.status == "not_available":
            if self.events or self.checked_from is not None or self.checked_to is not None:
                raise ValueError("not_available carries no events and no checked range")
            return self
        if self.checked_from is None or self.checked_to is None or self.checked_at is None:
            raise ValueError("a completed check must carry its date range and checked_at")
        if self.checked_from > self.checked_to:
            raise ValueError("checked_from must not be after checked_to")
        if self.status == "none_found" and self.events:
            raise ValueError("none_found must carry no events")
        if self.status == "events_found" and not self.events:
            raise ValueError("events_found must carry at least one event")
        for event in self.events:
            if event.company_id != self.company_id:
                raise ValueError("event company does not match the check company")
            if not self.checked_from <= event.filing_date <= self.checked_to:
                raise ValueError("event filing date is outside the checked range")
        return self
