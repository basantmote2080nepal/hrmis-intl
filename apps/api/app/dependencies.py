import uuid
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.errors import ForbiddenError, UnauthorizedError
from app.models.user import User, UserRole
from app.redis import get_redis
from app.repositories.user import UserRepository
from app.services import security
from app.services.ai import AiService
from app.services.auth import AuthService
from app.services.document import DocumentService

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_session)]
RedisDep = Annotated[Redis, Depends(get_redis)]


def get_auth_service(db: DbSession, redis: RedisDep) -> AuthService:
    return AuthService(db, redis)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_document_service(db: DbSession) -> DocumentService:
    return DocumentService(db)


DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]


def get_ai_service(db: DbSession) -> AiService:
    return AiService(db)


AiServiceDep = Annotated[AiService, Depends(get_ai_service)]


class CurrentIdentity:
    """Decoded access token: user + the session (sid) it was minted under."""

    def __init__(self, user: User, session_id: uuid.UUID) -> None:
        self.user = user
        self.session_id = session_id


async def get_current_identity(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentIdentity:
    if credentials is None:
        raise UnauthorizedError("Not authenticated")
    claims = security.decode_token(credentials.credentials, "access")
    user = await UserRepository(db).get_by_id(uuid.UUID(claims["sub"]))
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive")
    return CurrentIdentity(user=user, session_id=uuid.UUID(claims["sid"]))


CurrentIdentityDep = Annotated[CurrentIdentity, Depends(get_current_identity)]


async def require_admin(identity: CurrentIdentityDep) -> CurrentIdentity:
    if identity.user.role != UserRole.ADMIN:
        raise ForbiddenError("Admin access required")
    return identity


AdminIdentityDep = Annotated[CurrentIdentity, Depends(require_admin)]


async def require_editor(identity: CurrentIdentityDep) -> CurrentIdentity:
    """Editors and admins may publish/manage content; staff are read-only."""
    if identity.user.role not in (UserRole.ADMIN, UserRole.EDITOR):
        raise ForbiddenError("Editor access required")
    return identity


EditorIdentityDep = Annotated[CurrentIdentity, Depends(require_editor)]


def client_meta(request: Request) -> tuple[str, str]:
    """(user_agent, ip) for session audit rows."""
    ua = request.headers.get("User-Agent", "")
    ip = request.client.host if request.client else ""
    return ua, ip
