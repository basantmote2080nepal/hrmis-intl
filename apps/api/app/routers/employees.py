"""Employee endpoints — THIN. Reads: EMPLOYEES_READ (salary redacted unless the
caller also holds COMPENSATION_VIEW). Writes: EMPLOYEES_WRITE. Route names are the
API contract."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.dependencies import (
    EmployeeServiceDep,
    EmployeesReadDep,
    EmployeesWriteDep,
    LeaveServiceDep,
)
from app.pagination import CursorPage
from app.permissions import Permission, has_permission
from app.rate_limit import limiter
from app.schemas.employee import EmployeeCreate, EmployeeRead, EmployeeUpdate
from app.schemas.jurisdiction import EmployeeBenefitRead
from app.schemas.leave import LeaveBalanceRead

router = APIRouter(prefix="/employees", tags=["employees"])


def _can_see_comp(identity: EmployeesReadDep) -> bool:
    return has_permission(identity.user.role, Permission.COMPENSATION_VIEW)


@router.get("", response_model=CursorPage[EmployeeRead])
async def employees_list(
    employees: EmployeeServiceDep,
    identity: EmployeesReadDep,
    legal_entity_id: Annotated[uuid.UUID | None, Query()] = None,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[EmployeeRead]:
    items, next_cursor = await employees.list_page(
        legal_entity_id, cursor, limit, include_comp=_can_see_comp(identity)
    )
    return CursorPage(items=items, next_cursor=next_cursor)


@router.post("", response_model=EmployeeRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def employees_create(
    request: Request,
    payload: EmployeeCreate,
    employees: EmployeeServiceDep,
    _identity: EmployeesWriteDep,
) -> EmployeeRead:
    return await employees.create(payload)


@router.get("/{employee_id}", response_model=EmployeeRead)
async def employees_get(
    employee_id: uuid.UUID, employees: EmployeeServiceDep, identity: EmployeesReadDep
) -> EmployeeRead:
    return await employees.get(employee_id, include_comp=_can_see_comp(identity))


@router.patch("/{employee_id}", response_model=EmployeeRead)
async def employees_update(
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
    employees: EmployeeServiceDep,
    identity: EmployeesWriteDep,
) -> EmployeeRead:
    include_comp = has_permission(identity.user.role, Permission.COMPENSATION_VIEW)
    return await employees.update(employee_id, payload, include_comp=include_comp)


@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
async def employees_delete(
    employee_id: uuid.UUID, employees: EmployeeServiceDep, _identity: EmployeesWriteDep
) -> None:
    await employees.delete(employee_id)


@router.get("/{employee_id}/benefit", response_model=EmployeeBenefitRead)
async def employees_benefit(
    employee_id: uuid.UUID, employees: EmployeeServiceDep, _identity: EmployeesReadDep
) -> EmployeeBenefitRead:
    """The jurisdiction/nationality-driven end-of-service benefit for the profile."""
    return await employees.get_benefit(employee_id)


@router.get("/{employee_id}/leave-balance", response_model=LeaveBalanceRead)
async def employees_leave_balance(
    employee_id: uuid.UUID, leave: LeaveServiceDep, _identity: EmployeesReadDep
) -> LeaveBalanceRead:
    """Per-type annual leave entitlement / used / remaining for this employee."""
    return await leave.balance(employee_id)
