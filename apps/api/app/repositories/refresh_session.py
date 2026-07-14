import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.refresh_session import RefreshSession
from app.pagination import decode_cursor


class RefreshSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_active(self, session_id: uuid.UUID) -> RefreshSession | None:
        stmt = select(RefreshSession).where(
            RefreshSession.id == session_id,
            RefreshSession.deleted_at.is_(None),
            RefreshSession.expires_at > datetime.now(UTC),
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def create(
        self,
        user_id: uuid.UUID,
        current_jti: str,
        expires_at: datetime,
        user_agent: str = "",
        ip_address: str = "",
    ) -> RefreshSession:
        row = RefreshSession(
            user_id=user_id,
            current_jti=current_jti,
            expires_at=expires_at,
            user_agent=user_agent[:512],
            ip_address=ip_address[:64],
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def rotate(self, session_id: uuid.UUID, new_jti: str) -> None:
        stmt = (
            update(RefreshSession)
            .where(RefreshSession.id == session_id)
            .values(current_jti=new_jti, last_used_at=datetime.now(UTC))
        )
        await self._session.execute(stmt)

    async def soft_delete(self, session_id: uuid.UUID) -> None:
        stmt = (
            update(RefreshSession)
            .where(RefreshSession.id == session_id, RefreshSession.deleted_at.is_(None))
            .values(deleted_at=datetime.now(UTC))
        )
        await self._session.execute(stmt)

    async def soft_delete_all_for_user(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        stmt = (
            update(RefreshSession)
            .where(RefreshSession.user_id == user_id, RefreshSession.deleted_at.is_(None))
            .values(deleted_at=datetime.now(UTC))
            .returning(RefreshSession.id)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_active_page(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> list[RefreshSession]:
        """Cursor page ordered (created_at DESC, id DESC). Returns up to limit+1 rows —
        the service uses the extra row to derive next_cursor."""
        stmt = select(RefreshSession).where(
            RefreshSession.user_id == user_id,
            RefreshSession.deleted_at.is_(None),
            RefreshSession.expires_at > datetime.now(UTC),
        )
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    RefreshSession.created_at < after_created,
                    and_(
                        RefreshSession.created_at == after_created,
                        RefreshSession.id < after_id,
                    ),
                )
            )
        stmt = stmt.order_by(RefreshSession.created_at.desc(), RefreshSession.id.desc()).limit(
            limit + 1
        )
        return list((await self._session.execute(stmt)).scalars().all())
