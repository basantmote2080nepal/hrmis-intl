"""Leave domain: days/overlap/balance/transitions/permissions (UAE standard)."""

from datetime import date, timedelta

from httpx import AsyncClient

from app.models.user import UserRole
from tests._hrmis import (
    create_company,
    create_employee,
    create_entity,
    create_leave_request,
    create_leave_type,
    login,
    new_tenant,
    promote,
    set_user_tenant,
)


async def _setup(client: AsyncClient, auth: dict[str, str], *, days: int = 30) -> tuple[str, str]:
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme", jurisdiction="mainland_mohre"
    )
    emp = await create_employee(client, auth, entity_id)
    lt = await create_leave_type(client, auth, name="Annual Leave", days_per_year=days)
    return str(emp["id"]), str(lt["id"])


def _d(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


async def test_create_computes_inclusive_days_and_rejects_reversed_dates(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    emp_id, lt_id = await _setup(client, auth)

    resp = await create_leave_request(
        client, auth, emp_id, lt_id, start_date=_d(10), end_date=_d(14)
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["days"] == 5  # inclusive
    assert resp.json()["status"] == "pending"

    bad = await create_leave_request(
        client, auth, emp_id, lt_id, start_date=_d(14), end_date=_d(10)
    )
    assert bad.status_code == 400


async def test_overlap_blocks_pending_but_not_cancelled(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    emp_id, lt_id = await _setup(client, auth)

    first = await create_leave_request(
        client, auth, emp_id, lt_id, start_date=_d(10), end_date=_d(15)
    )
    assert first.status_code == 201
    overlap = await create_leave_request(
        client, auth, emp_id, lt_id, start_date=_d(14), end_date=_d(18)
    )
    assert overlap.status_code == 409  # overlaps a pending request

    # Cancel the first → the window frees up.
    await client.post(f"/api/v1/leave/requests/{first.json()['id']}/cancel", headers=auth)
    retry = await create_leave_request(
        client, auth, emp_id, lt_id, start_date=_d(14), end_date=_d(18)
    )
    assert retry.status_code == 201


async def test_balance_enforced_and_two_pending_race_caught_at_approve(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    emp_id, lt_id = await _setup(client, auth, days=10)  # tiny entitlement

    # Two non-overlapping pendings, each 6 days — individually fine vs 0 approved.
    a = await create_leave_request(client, auth, emp_id, lt_id, start_date=_d(10), end_date=_d(15))
    b = await create_leave_request(client, auth, emp_id, lt_id, start_date=_d(20), end_date=_d(25))
    assert a.status_code == 201 and b.status_code == 201

    # Approve the first (6 used). Approving the second (6 more) exceeds 10 → 409.
    ok = await client.post(f"/api/v1/leave/requests/{a.json()['id']}/approve", headers=auth)
    assert ok.status_code == 200
    race = await client.post(f"/api/v1/leave/requests/{b.json()['id']}/approve", headers=auth)
    assert race.status_code == 409


async def test_transitions_only_from_pending(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    emp_id, lt_id = await _setup(client, auth)
    req = await create_leave_request(
        client, auth, emp_id, lt_id, start_date=_d(10), end_date=_d(12)
    )
    rid = req.json()["id"]

    assert (
        await client.post(f"/api/v1/leave/requests/{rid}/approve", headers=auth)
    ).status_code == 200
    # Double-approve / cancel-after-decided → 409.
    assert (
        await client.post(f"/api/v1/leave/requests/{rid}/approve", headers=auth)
    ).status_code == 409
    assert (
        await client.post(f"/api/v1/leave/requests/{rid}/cancel", headers=auth)
    ).status_code == 409


async def test_year_boundary_counts_in_start_year(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    emp_id, lt_id = await _setup(client, auth)
    # Dec 30 → Jan 2 = 4 inclusive days, attributed to the December year.
    year = date.today().year
    req = await create_leave_request(
        client, auth, emp_id, lt_id, start_date=f"{year}-12-30", end_date=f"{year + 1}-01-02"
    )
    assert req.status_code == 201
    assert req.json()["days"] == 4
    await client.post(f"/api/v1/leave/requests/{req.json()['id']}/approve", headers=auth)

    balance = await client.get(f"/api/v1/employees/{emp_id}/leave-balance", headers=auth)
    assert balance.json()["year"] == date.today().year
    line = next(x for x in balance.json()["lines"] if x["leave_type_id"] == lt_id)
    # start year == current year in this test window → the 4 days are counted.
    expected_used = 4 if year == date.today().year else 0
    assert line["used"] == expected_used


async def test_permissions_create_and_approve(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    # HR manager builds the data + a request.
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    emp_id, lt_id = await _setup(client, auth)
    req = await create_leave_request(
        client, auth, emp_id, lt_id, start_date=_d(10), end_date=_d(12)
    )
    rid = req.json()["id"]

    # Supervisor (EMPLOYEES_READ only) cannot create or approve.
    await promote(registered_user["email"], UserRole.SUPERVISOR)
    sup = await login(client, registered_user)
    denied = await create_leave_request(
        client, sup, emp_id, lt_id, start_date=_d(40), end_date=_d(42)
    )
    assert denied.status_code == 403
    assert (
        await client.post(f"/api/v1/leave/requests/{rid}/approve", headers=sup)
    ).status_code == 403


async def test_leave_isolated_across_tenants(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth_a = await login(client, registered_user)
    emp_id, lt_id = await _setup(client, auth_a)
    await create_leave_request(client, auth_a, emp_id, lt_id, start_date=_d(10), end_date=_d(12))

    tenant_b = await new_tenant("tenant-b-leave")
    creds_b = {"email": "bob@b.example.com", "password": "correct-horse-9"}
    assert (await client.post("/api/v1/auth/register", json=creds_b)).status_code == 201
    await set_user_tenant(creds_b["email"], tenant_b)
    await promote(creds_b["email"], UserRole.HR_MANAGER)
    auth_b = await login(client, creds_b)

    listed_b = await client.get("/api/v1/leave/requests", headers=auth_b)
    assert listed_b.status_code == 200
    assert listed_b.json()["items"] == []
