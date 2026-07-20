import uuid

from sqlalchemy import Boolean, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, uuid_pk


class Tenant(Base, TimestampMixin, SoftDeleteMixin):
    """A customer organisation — the Row-Level-Security isolation boundary.

    Every HRMIS row carries a `tenant_id` FK to this table (see `TenantMixin`
    and ADR-0002). `tenants` is deliberately NOT itself RLS-enforced: platform
    operations (login, tenant provisioning) must see it before a tenant is known.
    `feature_flags` sells modules à la carte, e.g. {"ai": true, "payroll": false}.
    """

    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200))
    # Future subdomain / login lookup key (e.g. "acme" → acme.meridianhr.ae).
    slug: Mapped[str] = mapped_column(String(63), unique=True, index=True)
    feature_flags: Mapped[dict[str, bool]] = mapped_column(JSONB, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
