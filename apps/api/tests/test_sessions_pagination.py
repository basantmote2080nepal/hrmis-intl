from httpx import AsyncClient

from tests.conftest import login_mobile


async def _login_n_sessions(
    client: AsyncClient, creds: dict[str, str], n: int
) -> list[dict[str, str]]:
    return [await login_mobile(client, creds) for _ in range(n)]


async def test_sessions_cursor_pagination_walks_all_pages(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    sessions = await _login_n_sessions(client, registered_user, 5)
    auth = {"Authorization": f"Bearer {sessions[-1]['access_token']}"}

    seen: list[str] = []
    cursor: str | None = None
    pages = 0
    while True:
        params: dict[str, str | int] = {"limit": 2}
        if cursor:
            params["cursor"] = cursor
        resp = await client.get("/api/v1/auth/sessions", params=params, headers=auth)
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["items"]) <= 2
        seen.extend(item["id"] for item in body["items"])
        pages += 1
        cursor = body["next_cursor"]
        if cursor is None:
            break

    assert len(seen) == 5
    assert len(set(seen)) == 5  # no duplicates across pages
    assert pages >= 3


async def test_sessions_marks_current(client: AsyncClient, registered_user: dict[str, str]) -> None:
    await _login_n_sessions(client, registered_user, 2)
    latest = await login_mobile(client, registered_user)
    auth = {"Authorization": f"Bearer {latest['access_token']}"}
    resp = await client.get("/api/v1/auth/sessions", headers=auth)
    items = resp.json()["items"]
    assert sum(1 for i in items if i["is_current"]) == 1


async def test_revoke_session_soft_deletes_and_kills_refresh(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    victim = await login_mobile(client, registered_user)
    controller = await login_mobile(client, registered_user)
    auth = {"Authorization": f"Bearer {controller['access_token']}"}

    listing = await client.get("/api/v1/auth/sessions", headers=auth)
    items = listing.json()["items"]
    assert len(items) == 2
    victim_id = next(i["id"] for i in items if not i["is_current"])

    resp = await client.delete(f"/api/v1/auth/sessions/{victim_id}", headers=auth)
    assert resp.status_code == 204

    # Gone from the list (soft delete filtered)
    listing = await client.get("/api/v1/auth/sessions", headers=auth)
    assert len(listing.json()["items"]) == 1

    # Victim's refresh token is dead
    dead = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": victim["refresh_token"], "client": "mobile"},
    )
    assert dead.status_code == 401


async def test_revoke_other_users_session_404(client: AsyncClient) -> None:
    alice = {"email": "alice@example.com", "password": "password-alice1"}
    bob = {"email": "bob@example.com", "password": "password-bob-12"}
    for creds in (alice, bob):
        assert (await client.post("/api/v1/auth/register", json=creds)).status_code == 201
    alice_tokens = await login_mobile(client, alice)
    bob_tokens = await login_mobile(client, bob)

    bob_auth = {"Authorization": f"Bearer {bob_tokens['access_token']}"}
    bob_list = await client.get("/api/v1/auth/sessions", headers=bob_auth)
    bob_session_id = bob_list.json()["items"][0]["id"]

    alice_auth = {"Authorization": f"Bearer {alice_tokens['access_token']}"}
    resp = await client.delete(f"/api/v1/auth/sessions/{bob_session_id}", headers=alice_auth)
    assert resp.status_code == 404


async def test_invalid_cursor_400(client: AsyncClient, registered_user: dict[str, str]) -> None:
    tokens = await login_mobile(client, registered_user)
    auth = {"Authorization": f"Bearer {tokens['access_token']}"}
    resp = await client.get("/api/v1/auth/sessions", params={"cursor": "garbage!!"}, headers=auth)
    assert resp.status_code == 400
