"""Multi-tenancy mechanics — the single source of truth for Row-Level Security.

The RLS SQL lives in exactly one place (`rls_statements`) and is consumed by:
  1. Alembic migrations,
  2. the SQLAlchemy `after_create` DDL events (so `create_all` in tests installs
     identical RLS), and
  3. the CI policy test.
so the SQL can never drift between migrations and tests. See ADR-0002.
"""

import uuid

from sqlalchemy import DDL, Connection, MetaData, Table, event, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, SessionTransaction

# Transaction-local GUC holding the caller's tenant. Set with is_local=true
# (== SET LOCAL) so it is scoped to the transaction and cleared on pool checkin.
TENANT_GUC = "app.tenant_id"

POLICY_NAME = "tenant_isolation"

# Tables that carry `tenant_id` but are intentionally NOT RLS-enforced:
# `users` must be looked up by email before any tenant is known (login); `tenants`
# has no tenant_id. Both are scoped in the service layer instead. See ADR-0002.
_RLS_EXEMPT = frozenset({"users", "tenants"})

# NULLIF(...,'') so an unset OR blank GUC yields NULL — the row predicate then
# matches nothing and WITH CHECK rejects every write. "No tenant set" fails closed.
_PREDICATE = f"tenant_id = NULLIF(current_setting('{TENANT_GUC}', true), '')::uuid"


def tenant_tables(metadata: MetaData) -> list[Table]:
    """Every table with a `tenant_id` column that must be RLS-enforced."""
    return [
        table
        for table in metadata.sorted_tables
        if "tenant_id" in table.c and table.name not in _RLS_EXEMPT
    ]


def rls_statements(table_name: str) -> list[str]:
    """ENABLE + FORCE + (re)CREATE POLICY for one tenant table."""
    return [
        f"ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY",
        f"DROP POLICY IF EXISTS {POLICY_NAME} ON {table_name}",
        (
            f"CREATE POLICY {POLICY_NAME} ON {table_name} "
            f"USING ({_PREDICATE}) WITH CHECK ({_PREDICATE})"
        ),
    ]


def install_rls_ddl_events(metadata: MetaData) -> None:
    """Attach `after_create` DDL so `create_all` installs identical RLS.

    Call once after every tenant model is imported (from `app/models/__init__.py`).
    """
    for table in tenant_tables(metadata):
        for statement in rls_statements(table.name):
            event.listen(table, "after_create", DDL(statement))  # type: ignore[no-untyped-call]


def runtime_role_statements(role: str, password: str) -> list[str]:
    """Idempotent bootstrap for the non-superuser runtime role.

    RLS only bites a non-owner, non-superuser role, so the API, Celery, and the
    behavioural tests connect as this role. `role`/`password` come from config
    (trusted), never user input — DDL identifiers cannot be parameterized.
    """
    return [
        f"""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                CREATE ROLE {role} LOGIN PASSWORD '{password}';
            END IF;
        END $$;
        """,  # noqa: S608 — role/password are config-controlled DDL identifiers, not user input
        f"GRANT USAGE ON SCHEMA public TO {role}",
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {role}",
        f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {role}",
        (
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {role}"
        ),
        (f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {role}"),
    ]


def _arm_tenant_guc(
    session: Session, transaction: SessionTransaction, connection: Connection
) -> None:
    """after_begin listener — re-arm the tenant GUC on every new transaction.

    Reads `session.info["tenant_id"]`, so it survives a service-layer commit that
    opens a fresh transaction mid-request. No-op for untenanted sessions (login,
    admin, platform) which never set the info key.
    """
    tenant_id = session.info.get("tenant_id")
    if tenant_id is None:
        return
    connection.execute(
        text(f"SELECT set_config('{TENANT_GUC}', :tid, true)"),
        {"tid": str(tenant_id)},
    )


_guc_installed = False


def install_tenant_session_guc() -> None:
    """Register the `after_begin` GUC listener once (called from `app/db.py`)."""
    global _guc_installed
    if _guc_installed:
        return
    event.listen(Session, "after_begin", _arm_tenant_guc)
    _guc_installed = True


def current_tenant_id(session: AsyncSession) -> uuid.UUID:
    """The tenant the session is armed for — set on new tenant-owned rows.

    Raises if the session is untenanted (a service touching a tenant table must
    run on a tenant-armed session).
    """
    tenant_id = session.info.get("tenant_id")
    if not isinstance(tenant_id, uuid.UUID):
        raise RuntimeError("Session is not tenant-scoped — no app.tenant_id set")
    return tenant_id


async def arm_tenant(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    """Bind `session` to `tenant_id`: stamp `session.info` (so post-commit
    transactions re-arm via the listener) and set the GUC on the current
    transaction. Used by the request dependency and by Celery tasks.
    """
    session.info["tenant_id"] = tenant_id
    await session.execute(
        text(f"SELECT set_config('{TENANT_GUC}', :tid, true)"),
        {"tid": str(tenant_id)},
    )
