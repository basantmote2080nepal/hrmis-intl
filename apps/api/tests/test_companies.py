"""Company domain: role-gated CRUD under tenant RLS."""

from httpx import AsyncClient
from sqlalchemy import select

from app import db as app_db
from app.models.user import User, UserRole


async def _promote(email: str, role: UserRole) -> None:
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        user = (
            await session.execute(select(User).where(User.email == email.lower()))
        ).scalar_one()
        user.role = role
        await session.commit()


async def _login(client: AsyncClient, creds: dict[str, str]) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={**creds, "client": "mobile"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_create_requires_companies_manage(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    auth = await _login(client, registered_user)  # default role = employee
    resp = await client.post("/api/v1/companies", headers=auth, json={"name": "Acme"})
    assert resp.status_code == 403


async def test_company_crud_cycle(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await _promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await _login(client, registered_user)

    created = await client.post("/api/v1/companies", headers=auth, json={"name": "Acme Group"})
    assert created.status_code == 201, created.text
    company_id = created.json()["id"]

    got = await client.get(f"/api/v1/companies/{company_id}", headers=auth)
    assert got.status_code == 200
    assert got.json()["name"] == "Acme Group"

    patched = await client.patch(
        f"/api/v1/companies/{company_id}", headers=auth, json={"name": "Acme Holding"}
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Acme Holding"

    listed = await client.get("/api/v1/companies", headers=auth)
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1

    deleted = await client.delete(f"/api/v1/companies/{company_id}", headers=auth)
    assert deleted.status_code == 204
    assert (await client.get("/api/v1/companies", headers=auth)).json()["items"] == []
