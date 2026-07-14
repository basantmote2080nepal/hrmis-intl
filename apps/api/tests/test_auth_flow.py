from httpx import AsyncClient

from tests.conftest import login_mobile


async def test_register_login_me_web_flow(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    # Duplicate registration → 409
    dup = await client.post("/api/v1/auth/register", json=registered_user)
    assert dup.status_code == 409

    # Web login: access in body, refresh ONLY as HttpOnly cookie
    resp = await client.post("/api/v1/auth/login", json=registered_user)
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]
    assert body["refresh_token"] is None
    set_cookie = resp.headers["set-cookie"]
    assert "refresh_token=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "samesite=strict" in set_cookie.lower()
    assert "Path=/api/v1/auth" in set_cookie

    # Protected route with bearer access token
    me = await client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == registered_user["email"]


async def test_mobile_login_returns_refresh_in_body(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    body = await login_mobile(client, registered_user)
    assert body["access_token"]
    assert body["refresh_token"]


async def test_login_wrong_password_401(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": registered_user["email"], "password": "wrong-password-1"},
    )
    assert resp.status_code == 401


async def test_logout_revokes_session(client: AsyncClient, registered_user: dict[str, str]) -> None:
    tokens = await login_mobile(client, registered_user)
    out = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": tokens["refresh_token"], "client": "mobile"},
    )
    assert out.status_code == 204
    # Refresh after logout must fail
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"], "client": "mobile"},
    )
    assert resp.status_code == 401
