import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, uuid_pk


class UserRole(enum.StrEnum):
    """Local per-tenant roles — never derived from the directory; assigned in-app.

    Values ≤20 chars (the stored Enum length). Permissions map in
    `app/permissions.py`. See ADR-0002.
    """

    SUPER_ADMIN = "super_admin"
    HR_MANAGER = "hr_manager"
    OPS_MANAGER = "ops_manager"
    ACCOUNTS = "accounts"
    SUPERVISOR = "supervisor"
    PRO = "pro"
    EMPLOYEE = "employee"
    CLIENT_PORTAL = "client_portal"


class User(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "users"
    __table_args__ = (
        # Serves the admin users list keyset page (created_at, id) DESC.
        Index(
            "ix_users_active_page",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    # NULL = a platform SuperAdmin belonging to no tenant. `users` is deliberately
    # NOT RLS-enforced (login resolves a user before a tenant is known) — see ADR-0002.
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="RESTRICT"), index=True, default=None
    )
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    # NULL for directory-provisioned users — only bootstrap admins hold a local password.
    password_hash: Mapped[str | None] = mapped_column(String(255), default=None)
    is_active: Mapped[bool] = mapped_column(default=True)

    # External directory identifier (LDAP employeeID / SSO subject), if provisioned.
    employee_id: Mapped[str | None] = mapped_column(String(32), unique=True, default=None)
    full_name: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
        ),
        default=UserRole.EMPLOYEE,
    )
