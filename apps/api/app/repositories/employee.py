import uuid
from datetime import UTC, datetime

from sqlalchemy import Select, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee import Employee, EmployeeStatus
from app.pagination import decode_cursor


class EmployeeRepository:
    """SQL only. NO tenant_id predicate — RLS scopes every row (ADR-0002).

    `legal_entity_id` is an explicit business filter (which entity's staff), not a
    tenancy control.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, employee_id: uuid.UUID) -> Employee | None:
        stmt = select(Employee).where(
            Employee.id == employee_id, Employee.deleted_at.is_(None)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_employee_no(self, employee_no: str) -> Employee | None:
        stmt = select(Employee).where(
            Employee.employee_no == employee_no, Employee.deleted_at.is_(None)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    def add(self, employee: Employee) -> None:
        self._session.add(employee)

    def _active(self, legal_entity_id: uuid.UUID | None) -> Select[tuple[Employee]]:
        stmt = select(Employee).where(Employee.deleted_at.is_(None))
        if legal_entity_id is not None:
            stmt = stmt.where(Employee.legal_entity_id == legal_entity_id)
        return stmt

    async def list_active_page(
        self, legal_entity_id: uuid.UUID | None, cursor: str | None, limit: int
    ) -> list[Employee]:
        stmt = self._active(legal_entity_id)
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Employee.created_at < after_created,
                    and_(Employee.created_at == after_created, Employee.id < after_id),
                )
            )
        stmt = stmt.order_by(Employee.created_at.desc(), Employee.id.desc()).limit(limit + 1)
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_for_entity(self, legal_entity_id: uuid.UUID) -> list[Employee]:
        """All active employees of one entity — the dashboard aggregate source."""
        stmt = self._active(legal_entity_id).where(Employee.status == EmployeeStatus.ACTIVE)
        return list((await self._session.execute(stmt)).scalars().all())

    async def soft_delete(self, employee_id: uuid.UUID) -> Employee | None:
        employee = await self.get_by_id(employee_id)
        if employee is None:
            return None
        employee.deleted_at = datetime.now(UTC)
        return employee
