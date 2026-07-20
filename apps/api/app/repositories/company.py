import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.pagination import decode_cursor


class CompanyRepository:
    """SQL only. NO tenant_id predicate — Postgres RLS scopes every row (ADR-0002)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, company_id: uuid.UUID) -> Company | None:
        stmt = select(Company).where(Company.id == company_id, Company.deleted_at.is_(None))
        return (await self._session.execute(stmt)).scalar_one_or_none()

    def add(self, company: Company) -> None:
        self._session.add(company)

    async def list_active_page(self, cursor: str | None, limit: int) -> list[Company]:
        stmt = select(Company).where(Company.deleted_at.is_(None))
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Company.created_at < after_created,
                    and_(Company.created_at == after_created, Company.id < after_id),
                )
            )
        stmt = stmt.order_by(Company.created_at.desc(), Company.id.desc()).limit(limit + 1)
        return list((await self._session.execute(stmt)).scalars().all())

    async def soft_delete(self, company_id: uuid.UUID) -> Company | None:
        company = await self.get_by_id(company_id)
        if company is None:
            return None
        company.deleted_at = datetime.now(UTC)
        return company
