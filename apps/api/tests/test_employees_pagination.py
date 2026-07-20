"""Employee cursor pagination + cross-tenant isolation (RLS)."""

from httpx import AsyncClient

from app.models.user import UserRole
from tests._hrmis import (
    create_company,
    create_employee,
    create_entity,
    login,
    new_tenant,
    promote,
    set_user_tenant,
)


async def test_cursor_pagination_walks_all_employees(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme", jurisdiction="mainland_mohre"
    )
    for i in range(5):
        await create_employee(client, auth, entity_id, employee_no=f"E-{i}")

    seen: set[str] = set()
    cursor: str | None = None
    for _ in range(10):  # safety bound
        url = f"/api/v1/employees?limit=2{f'&cursor={cursor}' if cursor else ''}"
        page = (await client.get(url, headers=auth)).json()
        seen.update(item["id"] for item in page["items"])
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(seen) == 5


async def test_employees_isolated_across_tenants(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    # Tenant A (the fixture's demo tenant) fills a directory.
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth_a = await login(client, registered_user)
    company_id = await create_company(client, auth_a)
    entity_id = await create_entity(
        client, auth_a, company_id, name="Acme", jurisdiction="mainland_mohre"
    )
    await create_employee(client, auth_a, entity_id, employee_no="A-1")

    # Tenant B: a separate registered user bound to a different tenant.
    tenant_b = await new_tenant("tenant-b-emp")
    creds_b = {"email": "bob@b.example.com", "password": "correct-horse-9"}
    assert (await client.post("/api/v1/auth/register", json=creds_b)).status_code == 201
    await set_user_tenant(creds_b["email"], tenant_b)
    await promote(creds_b["email"], UserRole.HR_MANAGER)
    auth_b = await login(client, creds_b)

    listed_b = await client.get("/api/v1/employees", headers=auth_b)
    assert listed_b.status_code == 200
    assert listed_b.json()["items"] == []
