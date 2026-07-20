import enum
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Enum, ForeignKey, Index, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class ContractType(enum.StrEnum):
    LIMITED = "limited"
    UNLIMITED = "unlimited"


class EmployeeStatus(enum.StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


def _enum_col(enum_cls: type[enum.StrEnum]) -> Enum:
    return Enum(
        enum_cls,
        native_enum=False,
        length=20,
        values_callable=lambda e: [m.value for m in e],
    )


class Employee(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """A person employed by a legal entity.

    Money is stored in **fils** (minor units) as Numeric(12, 0)/Decimal — zero
    floats anywhere (ADR money rule). Document expiry dates live here as master
    data so the dashboard can compute expiring documents without the (later)
    employee_documents domain.
    """

    __tablename__ = "employees"
    __table_args__ = (
        Index(
            "ix_employees_active_page",
            "tenant_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        # employee_no is unique within a tenant (among live rows).
        Index(
            "uq_employees_tenant_no",
            "tenant_id",
            "employee_no",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("legal_entities.id", ondelete="RESTRICT"), index=True
    )
    employee_no: Mapped[str] = mapped_column(String(32))
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320), default="")
    # ISO-3166 alpha-2; 'AE' triggers the GPSSA pension benefit.
    nationality: Mapped[str] = mapped_column(String(2))
    designation: Mapped[str] = mapped_column(String(150), default="")
    department: Mapped[str] = mapped_column(String(150), default="")
    manager_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, default=None
    )
    contract_type: Mapped[ContractType] = mapped_column(
        _enum_col(ContractType), default=ContractType.UNLIMITED
    )
    date_joined: Mapped[date] = mapped_column(Date)
    date_of_birth: Mapped[date | None] = mapped_column(Date, default=None)
    basic_salary_fils: Mapped[Decimal] = mapped_column(Numeric(12, 0))
    allowances_fils: Mapped[Decimal] = mapped_column(Numeric(12, 0), default=Decimal(0))
    status: Mapped[EmployeeStatus] = mapped_column(
        _enum_col(EmployeeStatus), default=EmployeeStatus.ACTIVE
    )

    # Document-expiry master data — powers the dashboard's expiring-documents list.
    visa_expiry_date: Mapped[date | None] = mapped_column(Date, default=None)
    emirates_id_expiry_date: Mapped[date | None] = mapped_column(Date, default=None)
    labour_card_expiry_date: Mapped[date | None] = mapped_column(Date, default=None)
    passport_expiry_date: Mapped[date | None] = mapped_column(Date, default=None)
