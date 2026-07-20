"""Leave endpoints — THIN. Reads: EMPLOYEES_READ; create/cancel: EMPLOYEES_WRITE;
approve/reject: LEAVE_APPROVE. Route names are the API contract."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.dependencies import (
    EmployeesReadDep,
    EmployeesWriteDep,
    LeaveApproveDep,
    LeaveServiceDep,
)
from app.models.leave_request import LeaveStatus
from app.pagination import CursorPage
from app.rate_limit import limiter
from app.schemas.leave import (
    LeaveRequestCreate,
    LeaveRequestRead,
    LeaveTypeCreate,
    LeaveTypeRead,
)

router = APIRouter(prefix="/leave", tags=["leave"])


@router.get("/types", response_model=CursorPage[LeaveTypeRead])
async def leave_types_list(
    leave: LeaveServiceDep,
    _identity: EmployeesReadDep,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> CursorPage[LeaveTypeRead]:
    items, next_cursor = await leave.list_types(cursor, limit)
    return CursorPage(items=items, next_cursor=next_cursor)


@router.post("/types", response_model=LeaveTypeRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def leave_types_create(
    request: Request, payload: LeaveTypeCreate, leave: LeaveServiceDep, _identity: EmployeesWriteDep
) -> LeaveTypeRead:
    return await leave.create_type(payload)


@router.get("/requests", response_model=CursorPage[LeaveRequestRead])
async def leave_requests_list(
    leave: LeaveServiceDep,
    _identity: EmployeesReadDep,
    status_filter: Annotated[LeaveStatus | None, Query(alias="status")] = None,
    employee_id: Annotated[uuid.UUID | None, Query()] = None,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[LeaveRequestRead]:
    items, next_cursor = await leave.list_requests(status_filter, employee_id, cursor, limit)
    return CursorPage(items=items, next_cursor=next_cursor)


@router.post("/requests", response_model=LeaveRequestRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def leave_requests_create(
    request: Request,
    payload: LeaveRequestCreate,
    leave: LeaveServiceDep,
    _identity: EmployeesWriteDep,
) -> LeaveRequestRead:
    return await leave.create_request(payload)


@router.post("/requests/{request_id}/approve", response_model=LeaveRequestRead)
async def leave_requests_approve(
    request_id: uuid.UUID, leave: LeaveServiceDep, identity: LeaveApproveDep
) -> LeaveRequestRead:
    return await leave.approve(request_id, identity.user.id)


@router.post("/requests/{request_id}/reject", response_model=LeaveRequestRead)
async def leave_requests_reject(
    request_id: uuid.UUID, leave: LeaveServiceDep, identity: LeaveApproveDep
) -> LeaveRequestRead:
    return await leave.reject(request_id, identity.user.id)


@router.post("/requests/{request_id}/cancel", response_model=LeaveRequestRead)
async def leave_requests_cancel(
    request_id: uuid.UUID, leave: LeaveServiceDep, _identity: EmployeesWriteDep
) -> LeaveRequestRead:
    return await leave.cancel(request_id)
