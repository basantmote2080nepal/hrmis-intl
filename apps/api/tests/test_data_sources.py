"""Admin data-source registry CRUD. Uses an in-memory SQLite source so the
connection test hits a real (driver-backed) database without external setup."""

from httpx import AsyncClient
from sqlalchemy import select

from app import db as app_db
from app.models.user import User, UserRole


async def _login(client: AsyncClient, creds: dict[str, str]) -> str:
    resp = await client.post("/api/v1/auth/login", json={**creds, "client": "mobile"})
    assert resp.status_code == 200, resp.text
    return str(resp.json()["access_token"])


async def _promote(email: str, role: UserRole) -> None:
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        user = (await session.execute(select(User).where(User.email == email.lower()))).scalar_one()
        user.role = role
        await session.commit()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


_SOURCE = {"name": "Sample DB", "dialect": "sqlite", "database": ":memory:", "is_default": True}


async def test_create_requires_admin(client: AsyncClient, registered_user: dict[str, str]) -> None:
    token = await _login(client, registered_user)  # staff
    resp = await client.post("/api/v1/admin/data-sources", headers=_auth(token), json=_SOURCE)
    assert resp.status_code == 403


async def test_admin_crud_cycle(client: AsyncClient, registered_user: dict[str, str]) -> None:
    await _promote(registered_user["email"], UserRole.SUPER_ADMIN)
    token = await _login(client, registered_user)

    created = await client.post("/api/v1/admin/data-sources", headers=_auth(token), json=_SOURCE)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "Sample DB"
    assert body["dialect"] == "sqlite"
    assert "password" not in body  # never exposed
    source_id = body["id"]

    listed = await client.get("/api/v1/admin/data-sources", headers=_auth(token))
    assert any(s["id"] == source_id for s in listed.json())

    renamed = await client.patch(
        f"/api/v1/admin/data-sources/{source_id}", headers=_auth(token), json={"name": "Renamed"}
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Renamed"

    tested = await client.post(f"/api/v1/admin/data-sources/{source_id}/test", headers=_auth(token))
    assert tested.status_code == 200
    assert tested.json()["message"] == "Connection OK"

    deleted = await client.delete(f"/api/v1/admin/data-sources/{source_id}", headers=_auth(token))
    assert deleted.status_code == 204


async def test_sources_picker_lists_enabled(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await _promote(registered_user["email"], UserRole.SUPER_ADMIN)
    token = await _login(client, registered_user)
    await client.post("/api/v1/admin/data-sources", headers=_auth(token), json=_SOURCE)

    picker = await client.get("/api/v1/ai/sources", headers=_auth(token))
    assert picker.status_code == 200
    names = [s["name"] for s in picker.json()]
    assert "Sample DB" in names
