import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class DataSource(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """An external database the Ask-database assistant may query (ADR 0007).

    Connected with a READ-ONLY account supplied by the owning system; the
    password is Fernet-encrypted at rest and never returned by the API.
    ``allowed_tables`` "slices" the source: only those tables are visible to
    the LLM and executable by the SQL validator (empty = every introspected
    table). ``schema_cache`` holds the last introspection result
    ({table: [{name, type}, ...]}) — the single source of truth for the LLM
    schema summary and the validation allowlist.
    """

    __tablename__ = "data_sources"
    __table_args__ = (
        Index(
            "ix_data_sources_active_page",
            "tenant_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        # Name is unique WITHIN a tenant (not globally) — RLS scopes it per tenant.
        Index(
            "uq_data_sources_tenant_name",
            "tenant_id",
            "name",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(120))
    # postgres | mysql | mariadb | oracle | mssql | sqlite (sqlite: tests/demos)
    dialect: Mapped[str] = mapped_column(String(20))
    host: Mapped[str] = mapped_column(String(255), default="")
    port: Mapped[int | None] = mapped_column(default=None)
    database: Mapped[str] = mapped_column(String(255))
    username: Mapped[str] = mapped_column(String(120), default="")
    password_encrypted: Mapped[str] = mapped_column(String(1024), default="")
    # Dialect-specific extras, e.g. {"schema": "ai"} to pin a search path.
    options: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    # The "slicing" allowlist — table names the AI may see; [] = all tables.
    allowed_tables: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Last introspection: {table: [{"name": col, "type": str}, ...]}
    schema_cache: Mapped[dict[str, list[dict[str, str]]]] = mapped_column(JSON, default=dict)
    schema_refreshed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # Exactly one default source answers Ask-database when none is picked.
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
