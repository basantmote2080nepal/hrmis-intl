"""Legal entity service — owns transactions; repository owns SQL."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models.legal_entity import LegalEntity
from app.pagination import encode_cursor
from app.repositories.company import CompanyRepository
from app.repositories.legal_entity import LegalEntityRepository
from app.schemas.jurisdiction import JurisdictionPolicyRead
from app.schemas.legal_entity import (
    LegalEntityCreate,
    LegalEntityRead,
    LegalEntityUpdate,
)
from app.services.jurisdiction import resolve_entity_policies
from app.tenancy import current_tenant_id


class LegalEntityService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = LegalEntityRepository(db)
        self._companies = CompanyRepository(db)

    async def create(self, payload: LegalEntityCreate) -> LegalEntityRead:
        # RLS guarantees same-tenant; this yields a clean 404 for a bad company_id.
        if await self._companies.get_by_id(payload.company_id) is None:
            raise NotFoundError("Company not found")
        entity = LegalEntity(
            tenant_id=current_tenant_id(self._db),
            company_id=payload.company_id,
            name=payload.name,
            jurisdiction=payload.jurisdiction,
            trade_license_no=payload.trade_license_no,
        )
        self._repo.add(entity)
        await self._db.commit()
        await self._db.refresh(entity)
        return LegalEntityRead.model_validate(entity)

    async def list_page(
        self, cursor: str | None, limit: int
    ) -> tuple[list[LegalEntityRead], str | None]:
        rows = await self._repo.list_active_page(cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [LegalEntityRead.model_validate(row) for row in page]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    async def get(self, entity_id: uuid.UUID) -> LegalEntityRead:
        entity = await self._require(entity_id)
        return LegalEntityRead.model_validate(entity)

    async def update(
        self, entity_id: uuid.UUID, payload: LegalEntityUpdate
    ) -> LegalEntityRead:
        entity = await self._require(entity_id)
        if payload.name is not None:
            entity.name = payload.name
        if payload.jurisdiction is not None:
            entity.jurisdiction = payload.jurisdiction
        if payload.trade_license_no is not None:
            entity.trade_license_no = payload.trade_license_no
        await self._db.commit()
        await self._db.refresh(entity)
        return LegalEntityRead.model_validate(entity)

    async def delete(self, entity_id: uuid.UUID) -> None:
        entity = await self._repo.soft_delete(entity_id)
        if entity is None:
            raise NotFoundError("Legal entity not found")
        await self._db.commit()

    async def get_policies(self, entity_id: uuid.UUID) -> JurisdictionPolicyRead:
        entity = await self._require(entity_id)
        return JurisdictionPolicyRead.from_policy(resolve_entity_policies(entity.jurisdiction))

    async def _require(self, entity_id: uuid.UUID) -> LegalEntity:
        entity = await self._repo.get_by_id(entity_id)
        if entity is None:
            raise NotFoundError("Legal entity not found")
        return entity
