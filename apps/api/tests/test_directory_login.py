"""Directory (stub-backend) login — JIT provisioning, local-password coexistence.

conftest sets ENVIRONMENT=test with AUTH_BACKEND defaulting to stub;
stub users come from AUTH_STUB_USERS (dev.user:DevPassw0rd!).
"""

from httpx import AsyncClient
from sqlalchemy import func, select

from app import db as app_db
from app.models.user import User

STUB_LOGIN = {"email": "dev.user", "password": "DevPassw0rd!", "client": "mobile"}


async def _user_count() -> int:
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        return (await session.execute(select(func.count()).select_from(User))).scalar_one()


async def test_stub_login_jit_provisions_user(client: AsyncClient) -> None:
    resp = await client.post("/api/v1/auth/login", json=STUB_LOGIN)
    assert resp.status_code == 200, resp.text
    access = resp.json()["access_token"]

    me = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {access}"})
    body = me.json()
    assert body["email"] == "dev.user@stub.example.com"
    assert body["full_name"] == "Dev User"
    assert body["role"] == "employee"
    assert body["employee_id"] == "STUB-dev.user"


async def test_stub_login_second_time_reuses_row(client: AsyncClient) -> None:
    assert (await client.post("/api/v1/auth/login", json=STUB_LOGIN)).status_code == 200
    assert await _user_count() == 1
    assert (await client.post("/api/v1/auth/login", json=STUB_LOGIN)).status_code == 200
    assert await _user_count() == 1


async def test_stub_login_wrong_password_401(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "dev.user", "password": "wrong", "client": "mobile"},
    )
    assert resp.status_code == 401
    assert await _user_count() == 0


async def test_unknown_directory_user_401(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "no.such.user", "password": "whatever", "client": "mobile"},
    )
    assert resp.status_code == 401


async def test_local_password_login_still_works(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    resp = await client.post("/api/v1/auth/login", json={**registered_user, "client": "mobile"})
    assert resp.status_code == 200
