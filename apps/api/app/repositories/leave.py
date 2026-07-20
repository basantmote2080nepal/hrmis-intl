import uuid
from datetime import date

from sqlalchemy import and_, extract, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.leave_request import LeaveRequest, LeaveStatus
from app.models.leave_type import LeaveType
from app.pagination import decode_cursor

# Statuses that occupy the calendar (block overlaps). Cancelled/rejected free it up.
_BLOCKING = (LeaveStatus.PENDING, LeaveStatus.APPROVED)


class LeaveTypeRepository:
    """SQL only. NO tenant_id predicate — RLS scopes every row (ADR-0002)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, type_id: uuid.UUID) -> LeaveType | None:
        stmt = select(LeaveType).where(LeaveType.id == type_id, LeaveType.deleted_at.is_(None))
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_name(self, name: str) -> LeaveType | None:
        stmt = select(LeaveType).where(LeaveType.name == name, LeaveType.deleted_at.is_(None))
        return (await self._session.execute(stmt)).scalar_one_or_none()

    def add(self, leave_type: LeaveType) -> None:
        self._session.add(leave_type)

    async def list_active_page(self, cursor: str | None, limit: int) -> list[LeaveType]:
        stmt = select(LeaveType).where(LeaveType.deleted_at.is_(None))
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    LeaveType.created_at < after_created,
                    and_(LeaveType.created_at == after_created, LeaveType.id < after_id),
                )
            )
        stmt = stmt.order_by(LeaveType.created_at.desc(), LeaveType.id.desc()).limit(limit + 1)
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_all(self) -> list[LeaveType]:
        stmt = select(LeaveType).where(LeaveType.deleted_at.is_(None)).order_by(LeaveType.name)
        return list((await self._session.execute(stmt)).scalars().all())


class LeaveRequestRepository:
    """SQL only. NO tenant_id predicate — RLS scopes every row (ADR-0002)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, request_id: uuid.UUID) -> LeaveRequest | None:
        stmt = select(LeaveRequest).where(
            LeaveRequest.id == request_id, LeaveRequest.deleted_at.is_(None)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    def add(self, request: LeaveRequest) -> None:
        self._session.add(request)

    async def list_active_page(
        self,
        status: LeaveStatus | None,
        employee_id: uuid.UUID | None,
        cursor: str | None,
        limit: int,
    ) -> list[LeaveRequest]:
        stmt = select(LeaveRequest).where(LeaveRequest.deleted_at.is_(None))
        if status is not None:
            stmt = stmt.where(LeaveRequest.status == status)
        if employee_id is not None:
            stmt = stmt.where(LeaveRequest.employee_id == employee_id)
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    LeaveRequest.created_at < after_created,
                    and_(
                        LeaveRequest.created_at == after_created,
                        LeaveRequest.id < after_id,
                    ),
                )
            )
        stmt = stmt.order_by(LeaveRequest.created_at.desc(), LeaveRequest.id.desc()).limit(
            limit + 1
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def has_overlap(
        self,
        employee_id: uuid.UUID,
        start: date,
        end: date,
        exclude_id: uuid.UUID | None = None,
    ) -> bool:
        """True if a blocking (pending/approved) request overlaps [start, end]."""
        stmt = (
            select(func.count())
            .select_from(LeaveRequest)
            .where(
                LeaveRequest.deleted_at.is_(None),
                LeaveRequest.employee_id == employee_id,
                LeaveRequest.status.in_(_BLOCKING),
                LeaveRequest.start_date <= end,
                LeaveRequest.end_date >= start,
            )
        )
        if exclude_id is not None:
            stmt = stmt.where(LeaveRequest.id != exclude_id)
        return int((await self._session.execute(stmt)).scalar_one()) > 0

    async def approved_days_in_year(
        self,
        employee_id: uuid.UUID,
        leave_type_id: uuid.UUID,
        year: int,
        exclude_id: uuid.UUID | None = None,
    ) -> int:
        """Sum of APPROVED leave days for a type in a calendar year (by start_date)."""
        stmt = select(func.coalesce(func.sum(LeaveRequest.days), 0)).where(
            LeaveRequest.deleted_at.is_(None),
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.leave_type_id == leave_type_id,
            LeaveRequest.status == LeaveStatus.APPROVED,
            extract("year", LeaveRequest.start_date) == year,
        )
        if exclude_id is not None:
            stmt = stmt.where(LeaveRequest.id != exclude_id)
        return int((await self._session.execute(stmt)).scalar_one())
