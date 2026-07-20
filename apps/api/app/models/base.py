import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TenantMixin:
    """Adds `tenant_id` and marks the table for Row-Level-Security isolation.

    Every tenant-owned model uses this ALONGSIDE SoftDeleteMixin. Isolation is
    enforced by Postgres RLS policies (see `app/tenancy.py`), not by repository
    filters — repositories must NOT add a `tenant_id = …` predicate. The leading
    column of the model's cursor partial index becomes `tenant_id`. See ADR-0002.
    """

    # Services set this from the armed session's tenant on create
    # (`tenancy.current_tenant_id`). NOT NULL + the RLS WITH CHECK make a missing
    # or wrong tenant fail closed. See ADR-0002.
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="RESTRICT"), index=True
    )


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class SoftDeleteMixin:
    """Soft deletes ONLY — repositories must filter `deleted_at IS NULL`."""

    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)
