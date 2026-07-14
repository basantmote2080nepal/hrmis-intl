import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.data_source import DataSource


class DataSourceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_active(self, source_id: uuid.UUID) -> DataSource | None:
        stmt = select(DataSource).where(DataSource.id == source_id, DataSource.deleted_at.is_(None))
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_by_name(self, name: str) -> DataSource | None:
        stmt = select(DataSource).where(DataSource.name == name, DataSource.deleted_at.is_(None))
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_default(self) -> DataSource | None:
        stmt = (
            select(DataSource)
            .where(
                DataSource.deleted_at.is_(None),
                DataSource.enabled.is_(True),
                DataSource.is_default.is_(True),
            )
            .limit(1)
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def list_all(self, *, enabled_only: bool = False) -> list[DataSource]:
        """All live sources, default first then by name. Small bounded table —
        unpaginated (Department/QuickLink precedent)."""
        stmt = select(DataSource).where(DataSource.deleted_at.is_(None))
        if enabled_only:
            stmt = stmt.where(DataSource.enabled.is_(True))
        stmt = stmt.order_by(DataSource.is_default.desc(), DataSource.name)
        return list((await self._db.execute(stmt)).scalars())

    def add(self, source: DataSource) -> None:
        self._db.add(source)
