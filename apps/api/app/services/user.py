import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models.user import User
from app.repositories.user import UserRepository
from app.schemas.user import UserSelfUpdate


class UserService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = UserRepository(db)

    async def update_profile(self, user_id: uuid.UUID, payload: UserSelfUpdate) -> User:
        user = await self._repo.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found")
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        await self._db.commit()
        await self._db.refresh(user)
        return user
