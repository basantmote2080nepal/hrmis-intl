import pytest
from httpx import AsyncClient

from tests.conftest import login_mobile


@pytest.fixture
def captured_reset(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Intercept the Celery enqueue — captures (email, token) without a broker/worker."""
    captured: dict[str, str] = {}

    def fake_delay(email: str, token: str) -> None:
        captured["email"] = email
        captured["token"] = token

    monkeypatch.setattr("app.routers.auth.send_password_reset_email.delay", fake_delay)
    return captured


async def test_forgot_password_always_200_anti_enumeration(
    client: AsyncClient, registered_user: dict[str, str], captured_reset: dict[str, str]
) -> None:
    known = await client.post(
        "/api/v1/auth/forgot-password", json={"email": registered_user["email"]}
    )
    unknown = await client.post("/api/v1/auth/forgot-password", json={"email": "ghost@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()  # identical body — nothing to enumerate
    assert captured_reset["email"] == registered_user["email"]


async def test_reset_password_flow_revokes_sessions(
    client: AsyncClient, registered_user: dict[str, str], captured_reset: dict[str, str]
) -> None:
    tokens = await login_mobile(client, registered_user)
    resp = await client.post(
        "/api/v1/auth/forgot-password", json={"email": registered_user["email"]}
    )
    assert resp.status_code == 200

    new_password = "brand-new-pass-1"
    reset = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": captured_reset["token"], "new_password": new_password},
    )
    assert reset.status_code == 200

    # Old password dead, old sessions revoked, new password works
    old_login = await client.post("/api/v1/auth/login", json=registered_user)
    assert old_login.status_code == 401
    dead_refresh = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"], "client": "mobile"},
    )
    assert dead_refresh.status_code == 401
    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": registered_user["email"], "password": new_password},
    )
    assert new_login.status_code == 200


async def test_reset_with_bogus_token_401(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": "forged-token", "new_password": "whatever-pass-1"},
    )
    assert resp.status_code == 401
