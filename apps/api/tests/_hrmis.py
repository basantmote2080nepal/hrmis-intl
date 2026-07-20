"""Shared helpers for the HRMIS domain tests (companies/legal entities/employees)."""

import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select, text

from app import db as app_db
from app.models.user import User, UserRole


async def new_tenant(slug: str) -> uuid.UUID:
    """Insert a tenant via the runtime role (tenants is not RLS-scoped)."""
    assert app_db._session_factory is not None
    tenant_id = uuid.uuid4()
    async with app_db._session_factory() as session:
        await session.execute(
            text(
                "INSERT INTO tenants (id, name, slug, feature_flags, is_active,"
                " created_at, updated_at)"
                " VALUES (:id, :name, :slug, '{}', true, now(), now())"
            ),
            {"id": tenant_id, "name": slug, "slug": slug},
        )
        await session.commit()
    return tenant_id


async def set_user_tenant(email: str, tenant_id: uuid.UUID) -> None:
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        await session.execute(
            text("UPDATE users SET tenant_id = :tid WHERE email = :email"),
            {"tid": tenant_id, "email": email.lower()},
        )
        await session.commit()


async def promote(email: str, role: UserRole) -> None:
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        user = (
            await session.execute(select(User).where(User.email == email.lower()))
        ).scalar_one()
        user.role = role
        await session.commit()


async def login(client: AsyncClient, creds: dict[str, str]) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={**creds, "client": "mobile"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def create_company(
    client: AsyncClient, auth: dict[str, str], name: str = "Acme Group"
) -> str:
    resp = await client.post("/api/v1/companies", headers=auth, json={"name": name})
    assert resp.status_code == 201, resp.text
    return str(resp.json()["id"])


async def create_entity(
    client: AsyncClient,
    auth: dict[str, str],
    company_id: str,
    *,
    name: str,
    jurisdiction: str,
) -> str:
    resp = await client.post(
        "/api/v1/legal-entities",
        headers=auth,
        json={"company_id": company_id, "name": name, "jurisdiction": jurisdiction},
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["id"])


def employee_payload(entity_id: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "legal_entity_id": entity_id,
        "employee_no": "E-001",
        "first_name": "Rita",
        "last_name": "Shrestha",
        "nationality": "NP",
        "date_joined": "2022-01-01",
        "basic_salary_fils": "1000000",
        "allowances_fils": "200000",
    }
    payload.update(overrides)
    return payload


async def create_employee(
    client: AsyncClient, auth: dict[str, str], entity_id: str, **overrides: Any
) -> dict[str, Any]:
    resp = await client.post(
        "/api/v1/employees", headers=auth, json=employee_payload(entity_id, **overrides)
    )
    assert resp.status_code == 201, resp.text
    result: dict[str, Any] = resp.json()
    return result


async def create_leave_type(
    client: AsyncClient,
    auth: dict[str, str],
    *,
    name: str = "Annual Leave",
    days_per_year: int = 30,
    is_paid: bool = True,
) -> dict[str, Any]:
    resp = await client.post(
        "/api/v1/leave/types",
        headers=auth,
        json={"name": name, "days_per_year": days_per_year, "is_paid": is_paid},
    )
    assert resp.status_code == 201, resp.text
    result: dict[str, Any] = resp.json()
    return result


async def create_leave_request(
    client: AsyncClient,
    auth: dict[str, str],
    employee_id: str,
    leave_type_id: str,
    *,
    start_date: str,
    end_date: str,
    reason: str = "",
) -> Any:
    return await client.post(
        "/api/v1/leave/requests",
        headers=auth,
        json={
            "employee_id": employee_id,
            "leave_type_id": leave_type_id,
            "start_date": start_date,
            "end_date": end_date,
            "reason": reason,
        },
    )


async def create_employee_document(
    client: AsyncClient, auth: dict[str, str], employee_id: str, **overrides: Any
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "employee_id": employee_id,
        "document_type": "visa",
        "document_number": "VISA-1",
    }
    payload.update(overrides)
    resp = await client.post("/api/v1/employee-documents", headers=auth, json=payload)
    assert resp.status_code == 201, resp.text
    result: dict[str, Any] = resp.json()
    return result
