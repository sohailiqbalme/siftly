# m10_evaluation — NFR-8 data-provider compliance measurement (R-08).
#
# Re-verified from the code, not re-asserted: the 10 req/s ceiling is a
# constant the client enforces (a configured 100 req/s is capped to 10),
# pacing is measured with a fake clock, the User-Agent is required and
# carries the project + contact, every SEC URL is HTTPS, and the
# data-sources doc records the same verified limit. The Step 3 evidence
# (SEC's published 10 req/s limit, verified 2026-12-06) is cited in
# docs/04-specs/data-sources.md.

import httpx
import pytest

from app.core.config import settings
from app.modules.m1_acquisition.adapters.sec_edgar_client import (
    MAX_SEC_REQUESTS_PER_SECOND,
    SEC_COMPANY_FACTS_URL_TEMPLATE,
    SEC_DIRECTORY_URL,
    SEC_SUBMISSIONS_URL_TEMPLATE,
    SecEdgarClient,
    load_sec_rate_limit_rps,
)

pytestmark = [pytest.mark.evaluation, pytest.mark.unit]

TEST_USER_AGENT = "FYP-F-23-020 evaluation-test@example.com"


def test_nfr8_sec_rate_limit_is_capped_at_ten_requests_per_second() -> None:
    """NFR-8: the client never exceeds 10 req/s, whatever is configured."""
    assert MAX_SEC_REQUESTS_PER_SECOND == 10
    assert load_sec_rate_limit_rps() == 10
    with httpx.Client(trust_env=False) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            requests_per_second=100,
            http_client=http_client,
            sleep_fn=lambda _s: None,
        )
        assert client.requests_per_second == 10
    print("\nEVAL-RESULT nfr8 rate_limit_cap: pass (constant 10; configured 100 capped to 10)")


def test_nfr8_requests_are_paced_below_the_limit() -> None:
    """NFR-8: consecutive requests are paced 0.1s apart at 10 req/s."""
    sleeps: list[float] = []
    clock = [1000.0]

    def _fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    def _fake_clock() -> float:
        return clock[0]

    transport = httpx.MockTransport(
        lambda _request: httpx.Response(200, json={"0": {"cik_str": 1, "ticker": "TEST"}})
    )
    with httpx.Client(transport=transport, trust_env=False) as http_client:
        client = SecEdgarClient(
            user_agent=TEST_USER_AGENT,
            http_client=http_client,
            sleep_fn=_fake_sleep,
            clock_fn=_fake_clock,
        )
        client.fetch_company_directory()
        client.fetch_company_directory()
    assert len(sleeps) == 1
    assert sleeps[0] == pytest.approx(0.1)
    print("\nEVAL-RESULT nfr8 pacing: pass (second request slept 0.1s)")


def test_nfr8_user_agent_is_required_and_names_the_project_and_contact() -> None:
    """NFR-8: SEC automatic-access rules — a declared User-Agent on every request."""
    with pytest.raises(ValueError, match="User-Agent"):
        SecEdgarClient(user_agent="  ")
    assert "FYP-F-23-020" in settings.sec_user_agent
    assert "@" in settings.sec_user_agent
    for url in (
        SEC_DIRECTORY_URL,
        SEC_SUBMISSIONS_URL_TEMPLATE,
        SEC_COMPANY_FACTS_URL_TEMPLATE,
    ):
        assert url.startswith("https://"), url
    print(
        "\nEVAL-RESULT nfr8 user_agent_and_https: pass (declared UA with contact;"
        " all SEC URLs HTTPS)"
    )
