"""Employee domain: CRUD, duplicate-number conflict, compensation redaction, benefit."""

from httpx import AsyncClient

from app.models.user import UserRole
from tests._hrmis import (
    create_company,
    create_employee,
    create_entity,
    employee_payload,
    login,
    promote,
)


async def _entity(
    client: AsyncClient, auth: dict[str, str], jurisdiction: str = "mainland_mohre"
) -> str:
    company_id = await create_company(client, auth)
    return await create_entity(
        client, auth, company_id, name="Acme Trading", jurisdiction=jurisdiction
    )


async def test_create_and_duplicate_employee_no_conflicts(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    entity_id = await _entity(client, auth)

    await create_employee(client, auth, entity_id, employee_no="E-100")
    dup = await client.post(
        "/api/v1/employees", headers=auth, json=employee_payload(entity_id, employee_no="E-100")
    )
    assert dup.status_code == 409


async def test_compensation_visible_to_hr_manager(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    entity_id = await _entity(client, auth)
    created = await create_employee(client, auth, entity_id)
    assert created["basic_salary_fils"] == "1000000"
    assert created["allowances_fils"] == "200000"


async def test_compensation_redacted_for_supervisor(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    # HR manager creates the employee...
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    entity_id = await _entity(client, auth)
    employee = await create_employee(client, auth, entity_id)

    # ...then the same account, demoted to Supervisor (no COMPENSATION_VIEW), reads it.
    await promote(registered_user["email"], UserRole.SUPERVISOR)
    sup_auth = await login(client, registered_user)
    got = await client.get(f"/api/v1/employees/{employee['id']}", headers=sup_auth)
    assert got.status_code == 200
    assert got.json()["basic_salary_fils"] is None
    assert got.json()["allowances_fils"] is None


async def test_employee_benefit_uae_national_is_gpssa(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    entity_id = await _entity(client, auth, jurisdiction="difc")
    emp = await create_employee(client, auth, entity_id, nationality="AE")

    benefit = await client.get(f"/api/v1/employees/{emp['id']}/benefit", headers=auth)
    assert benefit.status_code == 200
    assert benefit.json()["kind"] == "gpssa"


async def test_employee_benefit_difc_non_national_is_dews(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    entity_id = await _entity(client, auth, jurisdiction="difc")
    emp = await create_employee(client, auth, entity_id, nationality="IN")

    benefit = (await client.get(f"/api/v1/employees/{emp['id']}/benefit", headers=auth)).json()
    assert benefit["kind"] == "dews"
