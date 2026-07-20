"""Employee-document domain: CRUD + renewal-chain archiving."""

from httpx import AsyncClient

from app.models.user import UserRole
from tests._hrmis import (
    create_company,
    create_employee,
    create_employee_document,
    create_entity,
    login,
    promote,
)


async def _employee(client: AsyncClient, auth: dict[str, str]) -> str:
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme Trading", jurisdiction="mainland_mohre"
    )
    emp = await create_employee(client, auth, entity_id)
    return str(emp["id"])


async def test_document_crud(client: AsyncClient, registered_user: dict[str, str]) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    employee_id = await _employee(client, auth)

    doc = await create_employee_document(
        client, auth, employee_id, expiry_date="2027-01-01", document_number="V-123"
    )
    assert doc["version"] == 1
    assert doc["is_archived"] is False

    listed = await client.get(
        f"/api/v1/employee-documents?employee_id={employee_id}", headers=auth
    )
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1

    patched = await client.patch(
        f"/api/v1/employee-documents/{doc['id']}", headers=auth, json={"document_number": "V-999"}
    )
    assert patched.status_code == 200
    assert patched.json()["document_number"] == "V-999"


async def test_renewal_archives_prior_and_bumps_version(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    employee_id = await _employee(client, auth)

    original = await create_employee_document(client, auth, employee_id, expiry_date="2025-01-01")
    renewal = await create_employee_document(
        client, auth, employee_id, expiry_date="2027-01-01", supersedes_id=original["id"]
    )
    assert renewal["version"] == 2
    assert renewal["supersedes_id"] == original["id"]

    # The superseded document is archived (drops out of the alert ladder).
    prior = await client.get(f"/api/v1/employee-documents/{original['id']}", headers=auth)
    assert prior.status_code == 200
    assert prior.json()["is_archived"] is True


async def test_create_requires_documents_manage(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    # HR manager builds the employee...
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    employee_id = await _employee(client, auth)

    # ...then a plain Employee (no DOCUMENTS_MANAGE) is refused.
    await promote(registered_user["email"], UserRole.EMPLOYEE)
    emp_auth = await login(client, registered_user)
    resp = await client.post(
        "/api/v1/employee-documents",
        headers=emp_auth,
        json={"employee_id": employee_id, "document_type": "visa"},
    )
    assert resp.status_code == 403
