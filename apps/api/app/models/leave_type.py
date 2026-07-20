import uuid

from sqlalchemy import Boolean, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class LeaveType(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """A category of leave per tenant (UAE Labour Law defaults seeded).

    `days_per_year` is the annual entitlement balances are computed against;
    0 = uncapped (no balance enforcement). `is_paid` is informational this phase
    (tiered sick-pay is a later payroll concern).
    """

    __tablename__ = "leave_types"
    __table_args__ = (
        Index(
            "ix_leave_types_active_page",
            "tenant_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_leave_types_tenant_name",
            "tenant_id",
            "name",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(100))
    days_per_year: Mapped[int] = mapped_column(default=0)
    is_paid: Mapped[bool] = mapped_column(Boolean, default=True)
