"""Unit-test fakes for the round-2 live wiring seams.

Most M8 unit tests drive the API facade with a MagicMock session and
patch the data seams they assert on. Conversation persistence and
ticker resolution are real-DB behaviour (covered by the integration
tests); here they are in-memory fakes so the mocked tests keep
asserting answer routing, not ORM plumbing. Synthetic TEST values only.
"""

from collections.abc import Iterator
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Session

from app.contracts.canonical import Company
from app.modules.m8_assistant import api as m8_api
from app.modules.m8_assistant import repository as m8_repository
from app.modules.m8_assistant.models import AssistantConversationRow


@pytest.fixture(autouse=True)
def _live_wiring_fakes() -> Iterator[None]:
    """In-memory conversations + stored-company fakes for unit tests."""
    conversations: dict[tuple[str, str], AssistantConversationRow] = {}

    def save_conversation(_db: Session, row: AssistantConversationRow) -> AssistantConversationRow:
        conversations[(row.user_id, row.id)] = row
        return row

    def get_conversation(
        _db: Session, user_id: str, conversation_id: str
    ) -> AssistantConversationRow | None:
        return conversations.get((user_id, conversation_id))

    def get_company(_db: Session, company_id: str) -> Company:
        return Company(
            company_id=company_id,
            name="Test Co",
            sector="Technology",
            market_code="US",
            fiscal_year_end_month=9,
            external_ids={"ticker": "TEST"},
        )

    with (
        patch.object(m8_repository, "save_conversation", save_conversation),
        patch.object(m8_repository, "get_conversation", get_conversation),
        patch.object(m8_api, "get_company", get_company),
        patch.object(
            m8_api,
            "find_company_by_ticker",
            side_effect=lambda _db, ticker: Company(
                company_id="comp-test",
                name="Test Co",
                sector="Technology",
                market_code="US",
                fiscal_year_end_month=9,
                external_ids={"ticker": ticker},
            ),
        ),
    ):
        yield
