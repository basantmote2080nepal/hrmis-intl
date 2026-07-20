from httpx import AsyncClient


async def test_me_requires_auth(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/users/me")
    assert resp.status_code == 401


async def test_me_rejects_garbage_token(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/users/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert resp.status_code == 401


async def test_me_response_never_leaks_password_hash(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    login = await client.post("/api/v1/auth/login", json={**registered_user, "client": "mobile"})
    token = login.json()["access_token"]
    me = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    body = me.json()
    assert set(body.keys()) == {
        "id",
        "email",
        "is_active",
        "created_at",
        "full_name",
        "role",
        "employee_id",
        "tenant_id",
    }


async def test_update_me_changes_name_but_not_role(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    login = await client.post("/api/v1/auth/login", json={**registered_user, "client": "mobile"})
    auth = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Attempt to sneak a role escalation alongside the name change.
    resp = await client.patch(
        "/api/v1/users/me", headers=auth, json={"full_name": "Rita Shrestha", "role": "admin"}
    )
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "Rita Shrestha"
    assert resp.json()["role"] == "employee"  # ignored extra field, no escalation

    me = await client.get("/api/v1/users/me", headers=auth)
    assert me.json()["full_name"] == "Rita Shrestha"


async def test_update_me_requires_auth(client: AsyncClient) -> None:
    resp = await client.patch("/api/v1/users/me", json={"full_name": "X"})
    assert resp.status_code == 401
