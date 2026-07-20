"""Company service — owns transactions; repository owns SQL."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models.company import Company
from app.pagination import encode_cursor
from app.repositories.company import CompanyRepository
from app.schemas.company import CompanyCreate, CompanyRead, CompanyUpdate
from app.tenancy import current_tenant_id


class CompanyService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = CompanyRepository(db)

    async def create(self, payload: CompanyCreate) -> CompanyRead:
        company = Company(tenant_id=current_tenant_id(self._db), name=payload.name)
        self._repo.add(company)
        await self._db.commit()
        await self._db.refresh(company)
        return CompanyRead.model_validate(company)

    async def list_page(
        self, cursor: str | None, limit: int
    ) -> tuple[list[CompanyRead], str | None]:
        rows = await self._repo.list_active_page(cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [CompanyRead.model_validate(row) for row in page]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    async def get(self, company_id: uuid.UUID) -> CompanyRead:
        company = await self._repo.get_by_id(company_id)
        if company is None:
            raise NotFoundError("Company not found")
        return CompanyRead.model_validate(company)

    async def update(self, company_id: uuid.UUID, payload: CompanyUpdate) -> CompanyRead:
        company = await self._repo.get_by_id(company_id)
        if company is None:
            raise NotFoundError("Company not found")
        if payload.name is not None:
            company.name = payload.name
        await self._db.commit()
        await self._db.refresh(company)
        return CompanyRead.model_validate(company)

    async def delete(self, company_id: uuid.UUID) -> None:
        company = await self._repo.soft_delete(company_id)
        if company is None:
            raise NotFoundError("Company not found")
        await self._db.commit()
