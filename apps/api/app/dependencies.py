import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.errors import ForbiddenError, UnauthorizedError
from app.models.user import User
from app.permissions import Permission, has_permission
from app.redis import get_redis
from app.repositories.user import UserRepository
from app.services import security
from app.services.ai import AiService
from app.services.auth import AuthService
from app.services.company import CompanyService
from app.services.dashboard import DashboardService
from app.services.document import DocumentService
from app.services.employee import EmployeeService
from app.services.employee_document import EmployeeDocumentService
from app.services.leave import LeaveService
from app.services.legal_entity import LegalEntityService
from app.services.notification import NotificationService
from app.tenancy import arm_tenant

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_session)]
RedisDep = Annotated[Redis, Depends(get_redis)]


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


async def get_tenant_db(identity: CurrentIdentityDep, db: DbSession) -> AsyncSession:
    """The request session, bound to the caller's tenant so RLS applies.

    Arms the transaction-local `app.tenant_id` GUC on the SAME session the
    identity lookup already opened (FastAPI caches `get_session` per request), and
    stamps `session.info` so post-commit transactions re-arm it. Platform users
    with no tenant get 403 — they cannot touch tenant-scoped data. See ADR-0002.
    """
    if identity.user.tenant_id is None:
        raise ForbiddenError("No tenant context for this account")
    await arm_tenant(db, identity.user.tenant_id)
    return db


TenantDbDep = Annotated[AsyncSession, Depends(get_tenant_db)]


def require_permission(
    permission: Permission,
) -> Callable[[CurrentIdentity], Awaitable[CurrentIdentity]]:
    """Dependency factory: 403 unless the caller's role holds `permission`.

    Authorize on the LOCAL role's permission (see `app/permissions.py`), never on
    a directory group. Prefer the pre-built alias Deps below in routers.
    """

    async def _dep(identity: CurrentIdentityDep) -> CurrentIdentity:
        if not has_permission(identity.user.role, permission):
            raise ForbiddenError(f"Requires permission: {permission.value}")
        return identity

    return _dep


UsersManageDep = Annotated[CurrentIdentity, Depends(require_permission(Permission.USERS_MANAGE))]
DocumentsManageDep = Annotated[
    CurrentIdentity, Depends(require_permission(Permission.DOCUMENTS_MANAGE))
]
DataSourcesManageDep = Annotated[
    CurrentIdentity, Depends(require_permission(Permission.DATA_SOURCES_MANAGE))
]
AiAdminDep = Annotated[CurrentIdentity, Depends(require_permission(Permission.AI_ADMIN))]
LeaveApproveDep = Annotated[CurrentIdentity, Depends(require_permission(Permission.LEAVE_APPROVE))]
CompaniesManageDep = Annotated[
    CurrentIdentity, Depends(require_permission(Permission.COMPANIES_MANAGE))
]
EmployeesReadDep = Annotated[
    CurrentIdentity, Depends(require_permission(Permission.EMPLOYEES_READ))
]
EmployeesWriteDep = Annotated[
    CurrentIdentity, Depends(require_permission(Permission.EMPLOYEES_WRITE))
]


def get_auth_service(db: DbSession, redis: RedisDep) -> AuthService:
    return AuthService(db, redis)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_document_service(db: TenantDbDep) -> DocumentService:
    return DocumentService(db)


DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]


def get_ai_service(db: TenantDbDep) -> AiService:
    return AiService(db)


AiServiceDep = Annotated[AiService, Depends(get_ai_service)]


def get_company_service(db: TenantDbDep) -> CompanyService:
    return CompanyService(db)


CompanyServiceDep = Annotated[CompanyService, Depends(get_company_service)]


def get_legal_entity_service(db: TenantDbDep) -> LegalEntityService:
    return LegalEntityService(db)


LegalEntityServiceDep = Annotated[LegalEntityService, Depends(get_legal_entity_service)]


def get_employee_service(db: TenantDbDep) -> EmployeeService:
    return EmployeeService(db)


EmployeeServiceDep = Annotated[EmployeeService, Depends(get_employee_service)]


def get_dashboard_service(db: TenantDbDep) -> DashboardService:
    return DashboardService(db)


DashboardServiceDep = Annotated[DashboardService, Depends(get_dashboard_service)]


def get_employee_document_service(db: TenantDbDep) -> EmployeeDocumentService:
    return EmployeeDocumentService(db)


EmployeeDocumentServiceDep = Annotated[
    EmployeeDocumentService, Depends(get_employee_document_service)
]


def get_notification_service(db: TenantDbDep) -> NotificationService:
    return NotificationService(db)


NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]


def get_leave_service(db: TenantDbDep) -> LeaveService:
    return LeaveService(db)


LeaveServiceDep = Annotated[LeaveService, Depends(get_leave_service)]


def client_meta(request: Request) -> tuple[str, str]:
    """(user_agent, ip) for session audit rows."""
    ua = request.headers.get("User-Agent", "")
    ip = request.client.host if request.client else ""
    return ua, ip
