"""multi-tenancy: tenants table, tenant_id columns, RLS, runtime role

Adds the tenant isolation layer (ADR-0002): a `tenants` table, a `tenant_id`
column on every tenant-owned table, tenant-leading partial indexes, the RLS
policies (rendered from app.tenancy so migrations and tests never drift), and the
non-superuser runtime role the API/Celery/tests connect as.

Revision ID: 0002_tenancy
Revises: 374411acc743
Create Date: 2026-07-20
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.config import get_settings
from app.tenancy import rls_statements, runtime_role_statements

revision: str = "0002_tenancy"
down_revision: str | None = "374411acc743"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Tenant tables that get tenant_id + RLS (users is scoped in-app, not by RLS).
_TENANT_TABLES = ("documents", "data_sources", "ai_query_logs")


def upgrade() -> None:
    bind = op.get_bind()

    # 1. tenants — the isolation boundary (not itself RLS-enforced).
    op.create_table(
        "tenants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=63), nullable=False),
        sa.Column("feature_flags", postgresql.JSONB(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_tenants_slug"), "tenants", ["slug"], unique=True)

    # 2. tenant_id columns (nullable for now, so existing rows can be backfilled).
    for table in ("users", *_TENANT_TABLES):
        op.add_column(
            table,
            sa.Column(
                "tenant_id",
                sa.Uuid(),
                sa.ForeignKey("tenants.id", ondelete="RESTRICT"),
                nullable=True,
            ),
        )

    # 3. Backfill: if any tenant-owned rows predate tenancy, park them under a demo
    #    tenant. Runs BEFORE FORCE RLS exists, so no GUC is required. `users` keep
    #    NULL (existing accounts become platform admins).
    orphan_count = bind.execute(
        sa.text(
            "SELECT (SELECT count(*) FROM documents)"
            " + (SELECT count(*) FROM data_sources)"
            " + (SELECT count(*) FROM ai_query_logs)"
        )
    ).scalar_one()
    if orphan_count:
        demo_id = uuid.uuid4()
        bind.execute(
            sa.text(
                "INSERT INTO tenants (id, name, slug, feature_flags, is_active,"
                " created_at, updated_at)"
                " VALUES (:id, 'Meridian Demo', 'meridian-demo', '{}', true, now(), now())"
            ),
            {"id": demo_id},
        )
        for table in _TENANT_TABLES:
            bind.execute(
                sa.text(f"UPDATE {table} SET tenant_id = :id WHERE tenant_id IS NULL"),  # noqa: S608
                {"id": demo_id},
            )

    # 4. Enforce NOT NULL on the three RLS tables (users stays nullable).
    for table in _TENANT_TABLES:
        op.alter_column(table, "tenant_id", existing_type=sa.Uuid(), nullable=False)

    # 5. Indexes: per-column tenant_id index + tenant-leading partial page indexes.
    for table in ("users", *_TENANT_TABLES):
        op.create_index(op.f(f"ix_{table}_tenant_id"), table, ["tenant_id"], unique=False)

    op.drop_index(
        "ix_documents_active_page", table_name="documents", postgresql_where=sa.text("deleted_at IS NULL")
    )
    op.create_index(
        "ix_documents_active_page",
        "documents",
        ["tenant_id", "created_at", "id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.drop_index(
        "ix_data_sources_active_page",
        table_name="data_sources",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_data_sources_active_page",
        "data_sources",
        ["tenant_id", "created_at", "id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    # data_sources.name is now unique WITHIN a tenant, not globally.
    op.drop_constraint("data_sources_name_key", "data_sources", type_="unique")
    op.create_index(
        "uq_data_sources_tenant_name",
        "data_sources",
        ["tenant_id", "name"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.drop_index(
        "ix_ai_query_logs_user_page",
        table_name="ai_query_logs",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_ai_query_logs_user_page",
        "ai_query_logs",
        ["tenant_id", "user_id", "created_at", "id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    # 6. Remap legacy roles to the HRMIS set (varchar column, so plain UPDATE).
    for old, new in (("admin", "super_admin"), ("editor", "hr_manager"), ("staff", "employee")):
        bind.execute(
            sa.text("UPDATE users SET role = :new WHERE role = :old"), {"old": old, "new": new}
        )

    # 7. RLS — rendered from the single source of truth so tests can never drift.
    for table in _TENANT_TABLES:
        for statement in rls_statements(table):
            op.execute(statement)

    # 8. The non-superuser runtime role the API/Celery/tests connect as.
    settings = get_settings()
    for statement in runtime_role_statements(settings.db_runtime_role, settings.db_runtime_password):
        op.execute(statement)


def downgrade() -> None:
    settings = get_settings()
    role = settings.db_runtime_role

    for table in _TENANT_TABLES:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {role}")
    op.execute(f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {role}")

    op.drop_index(
        "ix_ai_query_logs_user_page",
        table_name="ai_query_logs",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_ai_query_logs_user_page",
        "ai_query_logs",
        ["user_id", "created_at", "id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.drop_index(
        "uq_data_sources_tenant_name",
        table_name="data_sources",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_unique_constraint("data_sources_name_key", "data_sources", ["name"])
    op.drop_index(
        "ix_data_sources_active_page",
        table_name="data_sources",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "ix_data_sources_active_page",
        "data_sources",
        ["created_at", "id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    op.drop_index(
        "ix_documents_active_page", table_name="documents", postgresql_where=sa.text("deleted_at IS NULL")
    )
    op.create_index(
        "ix_documents_active_page",
        "documents",
        ["created_at", "id"],
        unique=False,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    for table in ("users", *_TENANT_TABLES):
        op.drop_index(op.f(f"ix_{table}_tenant_id"), table_name=table)
        op.drop_column(table, "tenant_id")

    op.drop_index(op.f("ix_tenants_slug"), table_name="tenants")
    op.drop_table("tenants")
