import datetime as dt
import uuid

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_query_log import AiQueryLog
from app.pagination import decode_cursor


class AiQueryLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, row: AiQueryLog) -> None:
        self._session.add(row)

    async def list_page(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> list[AiQueryLog]:
        stmt = select(AiQueryLog).where(
            AiQueryLog.user_id == user_id, AiQueryLog.deleted_at.is_(None)
        )
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    AiQueryLog.created_at < after_created,
                    and_(AiQueryLog.created_at == after_created, AiQueryLog.id < after_id),
                )
            )
        stmt = stmt.order_by(AiQueryLog.created_at.desc(), AiQueryLog.id.desc()).limit(limit + 1)
        return list((await self._session.execute(stmt)).scalars())

    async def clear_for_user(self, user_id: uuid.UUID) -> None:
        await self._session.execute(
            update(AiQueryLog)
            .where(AiQueryLog.user_id == user_id, AiQueryLog.deleted_at.is_(None))
            .values(deleted_at=dt.datetime.now(dt.UTC))
        )
