"""Employee service — owns transactions; repository owns SQL.

Compensation redaction happens HERE: `include_comp` (the caller's COMPENSATION_VIEW
permission) decides whether salary fields are populated. Never filter in the UI.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import ConflictError, NotFoundError
from app.models.employee import Employee
from app.pagination import encode_cursor
from app.repositories.employee import EmployeeRepository
from app.repositories.legal_entity import LegalEntityRepository
from app.schemas.employee import EmployeeCreate, EmployeeRead, EmployeeUpdate
from app.schemas.jurisdiction import EmployeeBenefitRead
from app.services.jurisdiction import resolve_employee_benefit, tenure_years
from app.tenancy import current_tenant_id


class EmployeeService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = EmployeeRepository(db)
        self._entities = LegalEntityRepository(db)

    async def create(self, payload: EmployeeCreate) -> EmployeeRead:
        if await self._entities.get_by_id(payload.legal_entity_id) is None:
            raise NotFoundError("Legal entity not found")
        if await self._repo.get_by_employee_no(payload.employee_no) is not None:
            raise ConflictError("Employee number already exists")
        employee = Employee(
            tenant_id=current_tenant_id(self._db),
            **payload.model_dump(),
        )
        self._repo.add(employee)
        await self._db.commit()
        await self._db.refresh(employee)
        return EmployeeRead.from_model(employee, include_comp=True)

    async def list_page(
        self,
        legal_entity_id: uuid.UUID | None,
        cursor: str | None,
        limit: int,
        *,
        include_comp: bool,
    ) -> tuple[list[EmployeeRead], str | None]:
        rows = await self._repo.list_active_page(legal_entity_id, cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [EmployeeRead.from_model(row, include_comp=include_comp) for row in page]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    async def get(self, employee_id: uuid.UUID, *, include_comp: bool) -> EmployeeRead:
        employee = await self._require(employee_id)
        return EmployeeRead.from_model(employee, include_comp=include_comp)

    async def update(
        self, employee_id: uuid.UUID, payload: EmployeeUpdate, *, include_comp: bool
    ) -> EmployeeRead:
        employee = await self._require(employee_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(employee, field, value)
        await self._db.commit()
        await self._db.refresh(employee)
        return EmployeeRead.from_model(employee, include_comp=include_comp)

    async def delete(self, employee_id: uuid.UUID) -> None:
        employee = await self._repo.soft_delete(employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")
        await self._db.commit()

    async def get_benefit(self, employee_id: uuid.UUID) -> EmployeeBenefitRead:
        employee = await self._require(employee_id)
        entity = await self._entities.get_by_id(employee.legal_entity_id)
        if entity is None:
            raise NotFoundError("Legal entity not found")
        tenure = tenure_years(employee.date_joined, datetime.now(UTC).date())
        benefit = resolve_employee_benefit(entity.jurisdiction, employee.nationality, tenure)
        return EmployeeBenefitRead.from_benefit(benefit)

    async def _require(self, employee_id: uuid.UUID) -> Employee:
        employee = await self._repo.get_by_id(employee_id)
        if employee is None:
            raise NotFoundError("Employee not found")
        return employee
