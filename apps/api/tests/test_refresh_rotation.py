from httpx import AsyncClient

from tests.conftest import login_mobile


async def test_refresh_rotates_and_detects_reuse(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    original = await login_mobile(client, registered_user)

    # First rotation succeeds and returns a NEW refresh token
    first = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": original["refresh_token"], "client": "mobile"},
    )
    assert first.status_code == 200
    rotated = first.json()
    assert rotated["refresh_token"] != original["refresh_token"]

    # REUSE: presenting the ORIGINAL (already-rotated) token kills the session
    reuse = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": original["refresh_token"], "client": "mobile"},
    )
    assert reuse.status_code == 401

    # The session is dead — even the newest token no longer works
    after = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": rotated["refresh_token"], "client": "mobile"},
    )
    assert after.status_code == 401


async def test_web_refresh_uses_cookie(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    login = await client.post("/api/v1/auth/login", json=registered_user)
    assert login.status_code == 200
    # httpx carries the cookie jar forward automatically
    resp = await client.post("/api/v1/auth/refresh", json={"client": "web"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]
    assert body["refresh_token"] is None  # web NEVER gets refresh in the body
    assert "refresh_token=" in resp.headers.get("set-cookie", "")


async def test_refresh_with_garbage_token_401(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": "not-a-jwt", "client": "mobile"}
    )
    assert resp.status_code == 401


async def test_access_token_rejected_as_refresh(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    tokens = await login_mobile(client, registered_user)
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["access_token"], "client": "mobile"},
    )
    assert resp.status_code == 401
