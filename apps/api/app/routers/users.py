from fastapi import APIRouter

from app.dependencies import CurrentIdentityDep, DbSession
from app.schemas.user import UserRead, UserSelfUpdate
from app.services.user import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
async def users_me(identity: CurrentIdentityDep) -> UserRead:
    return UserRead.model_validate(identity.user)


@router.patch("/me", response_model=UserRead)
async def users_update_me(
    payload: UserSelfUpdate, db: DbSession, identity: CurrentIdentityDep
) -> UserRead:
    user = await UserService(db).update_profile(identity.user.id, payload)
    return UserRead.model_validate(user)
