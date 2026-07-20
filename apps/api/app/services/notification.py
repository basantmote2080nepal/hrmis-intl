"""Notification service — in-app notifications (list, unread count, mark read)."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.pagination import encode_cursor
from app.repositories.notification import NotificationRepository
from app.schemas.notification import NotificationRead


class NotificationService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = NotificationRepository(db)

    async def list_page(
        self, cursor: str | None, limit: int
    ) -> tuple[list[NotificationRead], str | None]:
        rows = await self._repo.list_active_page(cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [NotificationRead.from_model(row) for row in page]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    async def unread_count(self) -> int:
        return await self._repo.count_unread()

    async def mark_read(self, notification_id: uuid.UUID) -> None:
        if not await self._repo.mark_read(notification_id):
            raise NotFoundError("Notification not found or already read")
        await self._db.commit()

    async def mark_all_read(self) -> int:
        count = await self._repo.mark_all_read()
        await self._db.commit()
        return count
