"""Document-expiry engine: pure ladder logic + idempotent scan."""

import uuid
from datetime import date, timedelta

import pytest
from httpx import AsyncClient

from app import db as app_db
from app.models.user import UserRole
from app.services.expiry import ExpiryScanner, applicable_step
from app.tenancy import arm_tenant
from tests._hrmis import (
    create_company,
    create_employee,
    create_employee_document,
    create_entity,
    login,
    promote,
)

_LADDER = [90, 60, 30, 15, 7, 1]


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        (100, None),  # further out than the widest threshold
        (90, 90),
        (45, 60),
        (30, 30),
        (8, 15),
        (7, 7),
        (1, 1),
        (0, 0),  # expires today → expired step
        (-5, 0),  # already expired
    ],
)
def test_applicable_step(days: int, expected: int | None) -> None:
    assert applicable_step(days, _LADDER) == expected


async def _scan(tenant_id: uuid.UUID, as_of: date) -> int:
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        await arm_tenant(session, tenant_id)
        return await ExpiryScanner(session, _LADDER).scan(as_of)


async def test_scan_is_idempotent_and_creates_notification(
    client: AsyncClient, registered_user: dict[str, str], demo_tenant: uuid.UUID
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme", jurisdiction="mainland_mohre"
    )
    emp = await create_employee(client, auth, entity_id)
    today = date.today()
    await create_employee_document(
        client, auth, str(emp["id"]), expiry_date=(today + timedelta(days=30)).isoformat()
    )

    # First scan raises exactly one notification; the re-run claims nothing.
    assert await _scan(demo_tenant, today) == 1
    assert await _scan(demo_tenant, today) == 0

    listed = await client.get("/api/v1/notifications", headers=auth)
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert len(items) == 1
    assert items[0]["category"] == "document_expiry"
    assert items[0]["is_read"] is False

    unread = await client.get("/api/v1/notifications/unread-count", headers=auth)
    assert unread.json()["unread"] == 1


async def test_scan_advances_to_next_ladder_step(
    client: AsyncClient, registered_user: dict[str, str], demo_tenant: uuid.UUID
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme", jurisdiction="difc"
    )
    emp = await create_employee(client, auth, entity_id)
    today = date.today()
    expiry = today + timedelta(days=7)
    await create_employee_document(client, auth, str(emp["id"]), expiry_date=expiry.isoformat())

    # 30 days out from expiry: step 30 fires. 7 days out: step 7 fires (new).
    assert await _scan(demo_tenant, expiry - timedelta(days=30)) == 1
    assert await _scan(demo_tenant, expiry - timedelta(days=20)) == 0  # still step 30
    assert await _scan(demo_tenant, today) == 1  # now step 7

    unread = await client.get("/api/v1/notifications/unread-count", headers=auth)
    assert unread.json()["unread"] == 2
