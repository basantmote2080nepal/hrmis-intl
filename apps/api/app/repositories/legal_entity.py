import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.legal_entity import LegalEntity
from app.pagination import decode_cursor


class LegalEntityRepository:
    """SQL only. NO tenant_id predicate — RLS scopes every row (ADR-0002)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, entity_id: uuid.UUID) -> LegalEntity | None:
        stmt = select(LegalEntity).where(
            LegalEntity.id == entity_id, LegalEntity.deleted_at.is_(None)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    def add(self, entity: LegalEntity) -> None:
        self._session.add(entity)

    async def list_active_page(self, cursor: str | None, limit: int) -> list[LegalEntity]:
        stmt = select(LegalEntity).where(LegalEntity.deleted_at.is_(None))
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    LegalEntity.created_at < after_created,
                    and_(LegalEntity.created_at == after_created, LegalEntity.id < after_id),
                )
            )
        stmt = stmt.order_by(LegalEntity.created_at.desc(), LegalEntity.id.desc()).limit(limit + 1)
        return list((await self._session.execute(stmt)).scalars().all())

    async def soft_delete(self, entity_id: uuid.UUID) -> LegalEntity | None:
        entity = await self.get_by_id(entity_id)
        if entity is None:
            return None
        entity.deleted_at = datetime.now(UTC)
        return entity
