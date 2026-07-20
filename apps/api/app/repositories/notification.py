import uuid
from datetime import UTC, datetime
from typing import cast

from sqlalchemy import CursorResult, and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.models.notification_dispatch import NotificationDispatch
from app.pagination import decode_cursor


class NotificationRepository:
    """SQL only. NO tenant_id predicate — RLS scopes every row (ADR-0002)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def add(self, notification: Notification) -> None:
        self._session.add(notification)

    async def list_active_page(self, cursor: str | None, limit: int) -> list[Notification]:
        stmt = select(Notification).where(Notification.deleted_at.is_(None))
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Notification.created_at < after_created,
                    and_(
                        Notification.created_at == after_created,
                        Notification.id < after_id,
                    ),
                )
            )
        stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(
            limit + 1
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def count_unread(self) -> int:
        stmt = (
            select(func.count())
            .select_from(Notification)
            .where(Notification.deleted_at.is_(None), Notification.read_at.is_(None))
        )
        return int((await self._session.execute(stmt)).scalar_one())

    async def mark_read(self, notification_id: uuid.UUID) -> bool:
        stmt = (
            update(Notification)
            .where(
                Notification.id == notification_id,
                Notification.deleted_at.is_(None),
                Notification.read_at.is_(None),
            )
            .values(read_at=datetime.now(UTC))
        )
        result = await self._session.execute(stmt)
        return int(cast(CursorResult[object], result).rowcount) > 0

    async def mark_all_read(self) -> int:
        stmt = (
            update(Notification)
            .where(Notification.deleted_at.is_(None), Notification.read_at.is_(None))
            .values(read_at=datetime.now(UTC))
        )
        result = await self._session.execute(stmt)
        return int(cast(CursorResult[object], result).rowcount)

    async def try_claim_dispatch(
        self, tenant_id: uuid.UUID, document_id: uuid.UUID, rule_step: int, channel: str
    ) -> bool:
        """Insert the dispatch marker; return True iff this call claimed the step
        (i.e. it did not already exist). The unique key makes the scan idempotent."""
        stmt = (
            pg_insert(NotificationDispatch)
            .values(
                tenant_id=tenant_id,
                employee_document_id=document_id,
                rule_step=rule_step,
                channel=channel,
            )
            .on_conflict_do_nothing(
                index_elements=["tenant_id", "employee_document_id", "rule_step", "channel"]
            )
            .returning(NotificationDispatch.id)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none() is not None
