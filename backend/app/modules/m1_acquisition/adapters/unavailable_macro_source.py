"""Fail-closed macro adapter used when a source is not configured.

Used when config/providers.yaml is missing, malformed, or lacks the
endpoint/series a source needs: the indicators report
``not_configured`` instead of resurrecting a hard-coded endpoint or
crashing the macro endpoint.
"""

from datetime import datetime

from app.contracts.macro import MacroSnapshot, MacroUnavailable


class UnavailableMacroSource:
    """MacroDataSource that reports every owned indicator not_configured."""

    def __init__(
        self,
        source_name: str,
        indicator_ids: tuple[str, ...],
        *,
        market_code: str = "US",
    ) -> None:
        self._source_name = source_name
        self._indicator_ids = indicator_ids
        self._market_code = market_code

    @property
    def source_name(self) -> str:
        """Publishing agency name shown to users."""
        return self._source_name

    @property
    def indicator_ids(self) -> tuple[str, ...]:
        """Canonical ids owned by this source."""
        return self._indicator_ids

    @property
    def market_code(self) -> str:
        """Market/country this source would describe."""
        return self._market_code

    def close(self) -> None:
        """No client to close; present for adapter lifecycle symmetry."""

    def fetch_snapshot(self, retrieved_at: datetime) -> MacroSnapshot:
        """Return every owned indicator unavailable (not_configured)."""
        return MacroSnapshot(
            indicators=[],
            unavailable=[
                MacroUnavailable(
                    id=indicator_id,
                    source=self._source_name,
                    reason_code="not_configured",
                    market_code=self._market_code,
                )
                for indicator_id in self._indicator_ids
            ],
            market_code=self._market_code,
            retrieved_at=retrieved_at,
        )
