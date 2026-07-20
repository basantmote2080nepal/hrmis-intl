"""AI router gating + history. AI_ENABLED=false in tests (conftest) — no LLM calls."""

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


async def test_chat_returns_503_when_ai_disabled(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    token = await _login(client, registered_user)
    resp = await client.post(
        "/api/v1/ai/chat", headers=_auth(token), json={"message": "hello", "scope": "all"}
    )
    assert resp.status_code == 503


async def test_database_scope_forbidden_for_staff(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    token = await _login(client, registered_user)  # staff
    resp = await client.post(
        "/api/v1/ai/chat", headers=_auth(token), json={"message": "count rows", "scope": "database"}
    )
    assert resp.status_code == 403


async def test_sources_requires_editor(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    token = await _login(client, registered_user)  # staff
    assert (await client.get("/api/v1/ai/sources", headers=_auth(token))).status_code == 403

    await _promote(registered_user["email"], UserRole.SUPER_ADMIN)
    editor_token = await _login(client, registered_user)
    ok = await client.get("/api/v1/ai/sources", headers=_auth(editor_token))
    assert ok.status_code == 200
    assert ok.json() == []  # no data sources registered


async def test_history_is_empty_and_clearable(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    token = await _login(client, registered_user)
    listed = await client.get("/api/v1/ai/history", headers=_auth(token))
    assert listed.status_code == 200
    assert listed.json()["items"] == []
    assert (await client.delete("/api/v1/ai/history", headers=_auth(token))).status_code == 204


async def test_chat_requires_auth(client: AsyncClient) -> None:
    assert (await client.post("/api/v1/ai/chat", json={"message": "x"})).status_code == 401
