from app.models.ai_query_log import AiQueryLog
from app.models.base import (
    Base,
    SoftDeleteMixin,
    TenantMixin,
    TimestampMixin,
    uuid_pk,
)
from app.models.company import Company
from app.models.data_source import DataSource
from app.models.document import Document
from app.models.employee import ContractType, Employee, EmployeeStatus
from app.models.employee_document import DocumentType, EmployeeDocument
from app.models.leave_request import LeaveRequest, LeaveStatus
from app.models.leave_type import LeaveType
from app.models.legal_entity import Jurisdiction, LegalEntity
from app.models.notification import Notification
from app.models.notification_dispatch import NotificationDispatch
from app.models.refresh_session import RefreshSession
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.tenancy import install_rls_ddl_events

# Attach the RLS DDL to every tenant table AFTER all models are registered on the
# metadata, so `create_all` (tests) installs the same policies the migrations do.
install_rls_ddl_events(Base.metadata)

__all__ = [
    "AiQueryLog",
    "Base",
    "Company",
    "ContractType",
    "DataSource",
    "Document",
    "DocumentType",
    "Employee",
    "EmployeeDocument",
    "EmployeeStatus",
    "Jurisdiction",
    "LeaveRequest",
    "LeaveStatus",
    "LeaveType",
    "LegalEntity",
    "Notification",
    "NotificationDispatch",
    "RefreshSession",
    "SoftDeleteMixin",
    "Tenant",
    "TenantMixin",
    "TimestampMixin",
    "User",
    "UserRole",
    "uuid_pk",
]
