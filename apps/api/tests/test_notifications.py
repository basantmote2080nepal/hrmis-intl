"""In-app notifications: mark-read semantics + cross-tenant isolation."""

import uuid
from datetime import date, timedelta

from httpx import AsyncClient

from app import db as app_db
from app.models.user import UserRole
from app.services.expiry import ExpiryScanner
from app.tenancy import arm_tenant
from tests._hrmis import (
    create_company,
    create_employee,
    create_employee_document,
    create_entity,
    login,
    new_tenant,
    promote,
    set_user_tenant,
)

_LADDER = [90, 60, 30, 15, 7, 1]


async def _seed_notification(
    client: AsyncClient, auth: dict[str, str], tenant_id: uuid.UUID
) -> None:
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme", jurisdiction="mainland_mohre"
    )
    emp = await create_employee(client, auth, entity_id)
    today = date.today()
    await create_employee_document(
        client, auth, str(emp["id"]), expiry_date=(today + timedelta(days=30)).isoformat()
    )
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        await arm_tenant(session, tenant_id)
        assert await ExpiryScanner(session, _LADDER).scan(today) == 1


async def test_mark_read_and_mark_all(
    client: AsyncClient, registered_user: dict[str, str], demo_tenant: uuid.UUID
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    await _seed_notification(client, auth, demo_tenant)

    listed = await client.get("/api/v1/notifications", headers=auth)
    notification_id = listed.json()["items"][0]["id"]

    marked = await client.post(f"/api/v1/notifications/{notification_id}/read", headers=auth)
    assert marked.status_code == 204
    assert (await client.get("/api/v1/notifications/unread-count", headers=auth)).json()[
        "unread"
    ] == 0

    # Marking again is a 404 (already read).
    again = await client.post(f"/api/v1/notifications/{notification_id}/read", headers=auth)
    assert again.status_code == 404

    all_read = await client.post("/api/v1/notifications/read-all", headers=auth)
    assert all_read.status_code == 200


async def test_notifications_isolated_across_tenants(
    client: AsyncClient, registered_user: dict[str, str], demo_tenant: uuid.UUID
) -> None:
    # Tenant A produces a notification.
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth_a = await login(client, registered_user)
    await _seed_notification(client, auth_a, demo_tenant)

    # Tenant B sees none of it (RLS).
    tenant_b = await new_tenant("tenant-b-notif")
    creds_b = {"email": "bob@b.example.com", "password": "correct-horse-9"}
    assert (await client.post("/api/v1/auth/register", json=creds_b)).status_code == 201
    await set_user_tenant(creds_b["email"], tenant_b)
    await promote(creds_b["email"], UserRole.HR_MANAGER)
    auth_b = await login(client, creds_b)

    listed_b = await client.get("/api/v1/notifications", headers=auth_b)
    assert listed_b.status_code == 200
    assert listed_b.json()["items"] == []
    assert (await client.get("/api/v1/notifications/unread-count", headers=auth_b)).json()[
        "unread"
    ] == 0
