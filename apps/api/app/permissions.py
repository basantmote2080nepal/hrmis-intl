"""Static role → permission map (ADR-0002).

Roles are local and per-tenant (never from the directory). Authorization checks
resolve a `Permission` from the caller's `UserRole` here — routers depend on
`require_permission(...)` (see `app/dependencies.py`), never on a role literal.
DB-driven custom roles are a later phase; this static map is the single source
of truth for now.
"""

import enum

from app.models.user import UserRole


class Permission(enum.StrEnum):
    USERS_MANAGE = "users:manage"
    COMPANIES_MANAGE = "companies:manage"
    EMPLOYEES_READ = "employees:read"
    EMPLOYEES_WRITE = "employees:write"
    # Gates the salary/allowance fields — Supervisor deliberately lacks it, so the
    # service returns the redacted EmployeeRead schema to supervisors.
    COMPENSATION_VIEW = "compensation:view"
    DOCUMENTS_MANAGE = "documents:manage"
    DATA_SOURCES_MANAGE = "data_sources:manage"
    AI_ADMIN = "ai:admin"
    LEAVE_APPROVE = "leave:approve"


_ALL: frozenset[Permission] = frozenset(Permission)

ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.SUPER_ADMIN: _ALL,
    UserRole.HR_MANAGER: _ALL - {Permission.DATA_SOURCES_MANAGE},
    UserRole.OPS_MANAGER: frozenset(
        {
            Permission.EMPLOYEES_READ,
            Permission.EMPLOYEES_WRITE,
            Permission.DOCUMENTS_MANAGE,
            Permission.LEAVE_APPROVE,
        }
    ),
    UserRole.ACCOUNTS: frozenset({Permission.EMPLOYEES_READ, Permission.COMPENSATION_VIEW}),
    UserRole.SUPERVISOR: frozenset({Permission.EMPLOYEES_READ}),
    UserRole.PRO: frozenset({Permission.EMPLOYEES_READ, Permission.DOCUMENTS_MANAGE}),
    UserRole.EMPLOYEE: frozenset(),
    UserRole.CLIENT_PORTAL: frozenset(),
}


def has_permission(role: UserRole, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())
