from collections.abc import Iterator

import pytest
from httpx import AsyncClient

from app.rate_limit import limiter


@pytest.fixture
def rate_limiting_on() -> Iterator[None]:
    limiter.enabled = True
    yield
    limiter.enabled = False


async def test_login_progressively_rate_limited(
    client: AsyncClient, rate_limiting_on: None
) -> None:
    payload = {"email": "limited@example.com", "password": "wrong-password-1"}
    statuses = [
        (await client.post("/api/v1/auth/login", json=payload)).status_code for _ in range(6)
    ]
    assert statuses[:5] == [401] * 5  # limit is 5/minute
    assert statuses[5] == 429
