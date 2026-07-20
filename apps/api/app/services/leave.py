"""Leave service — owns transactions; repository owns SQL.

Business rules (ADR/plan): days = inclusive calendar days attributed to the start
year; overlaps blocked against pending+approved; balance enforced at CREATE (fast
feedback vs approved) AND at APPROVE (authoritative — catches two-pendings races);
transitions only from pending. Uncapped types (days_per_year==0) skip balance.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import BadRequestError, ConflictError, NotFoundError
from app.models.leave_request import LeaveRequest, LeaveStatus
from app.pagination import encode_cursor
from app.repositories.employee import EmployeeRepository
from app.repositories.leave import LeaveRequestRepository, LeaveTypeRepository
from app.schemas.leave import (
    LeaveBalanceLine,
    LeaveBalanceRead,
    LeaveRequestCreate,
    LeaveRequestRead,
    LeaveTypeCreate,
    LeaveTypeRead,
)
from app.tenancy import current_tenant_id


class LeaveService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._types = LeaveTypeRepository(db)
        self._requests = LeaveRequestRepository(db)
        self._employees = EmployeeRepository(db)

    # ── Leave types ──────────────────────────────────────────────
    async def create_type(self, payload: LeaveTypeCreate) -> LeaveTypeRead:
        if await self._types.get_by_name(payload.name) is not None:
            raise ConflictError("Leave type already exists")
        from app.models.leave_type import LeaveType

        leave_type = LeaveType(
            tenant_id=current_tenant_id(self._db),
            name=payload.name,
            days_per_year=payload.days_per_year,
            is_paid=payload.is_paid,
        )
        self._types.add(leave_type)
        await self._db.commit()
        await self._db.refresh(leave_type)
        return LeaveTypeRead.model_validate(leave_type)

    async def list_types(
        self, cursor: str | None, limit: int
    ) -> tuple[list[LeaveTypeRead], str | None]:
        rows = await self._types.list_active_page(cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [LeaveTypeRead.model_validate(row) for row in page]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    # ── Leave requests ───────────────────────────────────────────
    async def create_request(self, payload: LeaveRequestCreate) -> LeaveRequestRead:
        if payload.end_date < payload.start_date:
            raise BadRequestError("end_date must be on or after start_date")
        if await self._employees.get_by_id(payload.employee_id) is None:
            raise NotFoundError("Employee not found")
        leave_type = await self._types.get_by_id(payload.leave_type_id)
        if leave_type is None:
            raise NotFoundError("Leave type not found")

        days = (payload.end_date - payload.start_date).days + 1
        if await self._requests.has_overlap(
            payload.employee_id, payload.start_date, payload.end_date
        ):
            raise ConflictError("Overlapping leave request for this employee")

        if leave_type.days_per_year > 0:
            used = await self._requests.approved_days_in_year(
                payload.employee_id, leave_type.id, payload.start_date.year
            )
            if used + days > leave_type.days_per_year:
                raise ConflictError(
                    f"Insufficient balance: {leave_type.days_per_year - used} day(s) remaining"
                )

        request = LeaveRequest(
            tenant_id=current_tenant_id(self._db),
            employee_id=payload.employee_id,
            leave_type_id=payload.leave_type_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            days=days,
            reason=payload.reason,
        )
        self._requests.add(request)
        await self._db.commit()
        await self._db.refresh(request)
        return LeaveRequestRead.model_validate(request)

    async def list_requests(
        self,
        status: LeaveStatus | None,
        employee_id: uuid.UUID | None,
        cursor: str | None,
        limit: int,
    ) -> tuple[list[LeaveRequestRead], str | None]:
        rows = await self._requests.list_active_page(status, employee_id, cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [LeaveRequestRead.model_validate(row) for row in page]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    async def approve(self, request_id: uuid.UUID, actor_id: uuid.UUID) -> LeaveRequestRead:
        request = await self._pending(request_id)
        leave_type = await self._types.get_by_id(request.leave_type_id)
        if leave_type is not None and leave_type.days_per_year > 0:
            # Authoritative re-check: only approved rows count, excluding this one.
            used = await self._requests.approved_days_in_year(
                request.employee_id,
                request.leave_type_id,
                request.start_date.year,
                exclude_id=request.id,
            )
            if used + request.days > leave_type.days_per_year:
                raise ConflictError("Approving would exceed the annual entitlement")
        request.status = LeaveStatus.APPROVED
        request.decided_by = actor_id
        request.decided_at = datetime.now(UTC)
        await self._db.commit()
        await self._db.refresh(request)
        return LeaveRequestRead.model_validate(request)

    async def reject(self, request_id: uuid.UUID, actor_id: uuid.UUID) -> LeaveRequestRead:
        request = await self._pending(request_id)
        request.status = LeaveStatus.REJECTED
        request.decided_by = actor_id
        request.decided_at = datetime.now(UTC)
        await self._db.commit()
        await self._db.refresh(request)
        return LeaveRequestRead.model_validate(request)

    async def cancel(self, request_id: uuid.UUID) -> LeaveRequestRead:
        request = await self._pending(request_id)
        request.status = LeaveStatus.CANCELLED
        await self._db.commit()
        await self._db.refresh(request)
        return LeaveRequestRead.model_validate(request)

    # ── Balance ──────────────────────────────────────────────────
    async def balance(self, employee_id: uuid.UUID) -> LeaveBalanceRead:
        if await self._employees.get_by_id(employee_id) is None:
            raise NotFoundError("Employee not found")
        year = datetime.now(UTC).year
        lines: list[LeaveBalanceLine] = []
        for leave_type in await self._types.list_all():
            used = await self._requests.approved_days_in_year(employee_id, leave_type.id, year)
            uncapped = leave_type.days_per_year == 0
            remaining = 0 if uncapped else max(0, leave_type.days_per_year - used)
            lines.append(
                LeaveBalanceLine(
                    leave_type_id=leave_type.id,
                    leave_type_name=leave_type.name,
                    is_paid=leave_type.is_paid,
                    uncapped=uncapped,
                    entitlement=leave_type.days_per_year,
                    used=used,
                    remaining=remaining,
                )
            )
        return LeaveBalanceRead(year=year, lines=lines)

    async def _pending(self, request_id: uuid.UUID) -> LeaveRequest:
        request = await self._requests.get_by_id(request_id)
        if request is None:
            raise NotFoundError("Leave request not found")
        if request.status != LeaveStatus.PENDING:
            raise ConflictError(f"Request is {request.status.value}, not pending")
        return request
