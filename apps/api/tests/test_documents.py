"""Document domain: upload → list → get → download → update → delete, role-gated.

Uploads hit the real MinIO bucket (conftest provisions it); text/plain content
is extracted into content_text for the AI corpus.
"""

import uuid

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


_FILE = ("note.txt", b"Quarterly revenue rose 12 percent.", "text/plain")


async def test_upload_requires_editor_role(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    token = await _login(client, registered_user)  # default role = employee
    resp = await client.post(
        "/api/v1/documents",
        headers=_auth(token),
        data={"title": "Blocked"},
        files={"file": _FILE},
    )
    assert resp.status_code == 403


async def test_editor_uploads_lists_and_gets_document(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await _promote(registered_user["email"], UserRole.OPS_MANAGER)
    token = await _login(client, registered_user)

    created = await client.post(
        "/api/v1/documents",
        headers=_auth(token),
        data={"title": "Q4 report", "description": "Numbers", "tags": "finance,report"},
        files={"file": _FILE},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["title"] == "Q4 report"
    assert body["tags"] == ["finance", "report"]
    assert body["is_published"] is True
    doc_id = body["id"]

    listed = await client.get("/api/v1/documents", headers=_auth(token))
    assert listed.status_code == 200
    assert any(item["id"] == doc_id for item in listed.json()["items"])

    fetched = await client.get(f"/api/v1/documents/{doc_id}", headers=_auth(token))
    assert fetched.status_code == 200
    assert fetched.json()["file_name"] == "note.txt"


async def test_download_link_returns_presigned_url(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await _promote(registered_user["email"], UserRole.OPS_MANAGER)
    token = await _login(client, registered_user)
    created = await client.post(
        "/api/v1/documents", headers=_auth(token), data={"title": "Doc"}, files={"file": _FILE}
    )
    doc_id = created.json()["id"]

    link = await client.get(f"/api/v1/documents/{doc_id}/download-link", headers=_auth(token))
    assert link.status_code == 200
    assert link.json()["url"].startswith("http")


async def test_update_can_unpublish_and_edit(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await _promote(registered_user["email"], UserRole.SUPER_ADMIN)
    token = await _login(client, registered_user)
    created = await client.post(
        "/api/v1/documents", headers=_auth(token), data={"title": "Draft"}, files={"file": _FILE}
    )
    doc_id = created.json()["id"]

    updated = await client.patch(
        f"/api/v1/documents/{doc_id}",
        headers=_auth(token),
        json={"title": "Final", "published": False},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Final"
    assert updated.json()["is_published"] is False


async def test_delete_removes_document(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await _promote(registered_user["email"], UserRole.OPS_MANAGER)
    token = await _login(client, registered_user)
    created = await client.post(
        "/api/v1/documents", headers=_auth(token), data={"title": "Temp"}, files={"file": _FILE}
    )
    doc_id = created.json()["id"]

    deleted = await client.delete(f"/api/v1/documents/{doc_id}", headers=_auth(token))
    assert deleted.status_code == 204

    gone = await client.get(f"/api/v1/documents/{doc_id}", headers=_auth(token))
    assert gone.status_code == 404


async def test_list_requires_auth(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/documents")).status_code == 401


async def test_get_unknown_document_404(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    token = await _login(client, registered_user)
    resp = await client.get(f"/api/v1/documents/{uuid.uuid4()}", headers=_auth(token))
    assert resp.status_code == 404
