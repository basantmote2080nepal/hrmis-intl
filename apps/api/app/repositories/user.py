import uuid

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.pagination import decode_cursor


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        stmt = select(User).where(User.id == user_id, User.deleted_at.is_(None))
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.lower(), User.deleted_at.is_(None))
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def create(self, email: str, password_hash: str) -> User:
        user = User(email=email.lower(), password_hash=password_hash)
        self._session.add(user)
        await self._session.flush()
        return user

    async def create_directory_user(
        self,
        email: str,
        full_name: str,
        employee_id: str | None,
    ) -> User:
        user = User(
            email=email.lower(),
            password_hash=None,
            full_name=full_name[:200],
            employee_id=employee_id,
        )
        self._session.add(user)
        await self._session.flush()
        return user

    async def list_active_page(self, cursor: str | None, limit: int) -> list[User]:
        """Cursor page ordered (created_at DESC, id DESC); returns up to limit+1 rows."""
        stmt = select(User).where(User.deleted_at.is_(None))
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    User.created_at < after_created,
                    and_(User.created_at == after_created, User.id < after_id),
                )
            )
        stmt = stmt.order_by(User.created_at.desc(), User.id.desc()).limit(limit + 1)
        return list((await self._session.execute(stmt)).scalars().all())
