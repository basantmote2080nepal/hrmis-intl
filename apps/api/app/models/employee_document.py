import enum
import uuid
from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class DocumentType(enum.StrEnum):
    PASSPORT = "passport"
    VISA = "visa"
    EMIRATES_ID = "emirates_id"
    LABOUR_CARD = "labour_card"
    INSURANCE = "insurance"
    CONTRACT = "contract"
    CERTIFICATE = "certificate"
    OTHER = "other"


class EmployeeDocument(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """A typed, expiry-tracked document belonging to an employee.

    Copies the Document domain's file-in-object-storage shape (file_key optional
    for metadata-only records) and adds the expiry + renewal-chain fields the
    expiry engine scans. A renewal points `supersedes_id` at the prior document,
    which is archived (`is_archived`) and drops out of the alert ladder.
    """

    __tablename__ = "employee_documents"
    __table_args__ = (
        Index(
            "ix_employee_documents_active_page",
            "tenant_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        # Serves the expiry scan: live, non-archived docs with an expiry set.
        Index(
            "ix_employee_documents_expiry_scan",
            "tenant_id",
            "expiry_date",
            postgresql_where=text("deleted_at IS NULL AND is_archived = false"),
        ),
        Index("ix_employee_documents_employee_id", "employee_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), index=False
    )
    document_type: Mapped[DocumentType] = mapped_column(
        Enum(
            DocumentType,
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    document_number: Mapped[str] = mapped_column(String(100), default="")
    issue_date: Mapped[date | None] = mapped_column(Date, default=None)
    expiry_date: Mapped[date | None] = mapped_column(Date, default=None)

    # Object-storage metadata (optional — a record may be metadata-only).
    file_key: Mapped[str] = mapped_column(String(512), default="")
    file_name: Mapped[str] = mapped_column(String(300), default="")
    content_type: Mapped[str] = mapped_column(String(150), default="")
    size_bytes: Mapped[int] = mapped_column(default=0)

    # Renewal chain: a new document supersedes the prior one, which is archived.
    version: Mapped[int] = mapped_column(default=1)
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("employee_documents.id", ondelete="SET NULL"), nullable=True, default=None
    )
    is_archived: Mapped[bool] = mapped_column(default=False)
