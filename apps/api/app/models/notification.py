import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class Notification(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """An in-app notification. `read_at` NULL = unread. Tenant-scoped; produced by
    the expiry engine (category "document_expiry") and shown in the top-bar bell."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index(
            "ix_notifications_active_page",
            "tenant_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        # Unread-count / unread-list fast path.
        Index(
            "ix_notifications_unread",
            "tenant_id",
            postgresql_where=text("deleted_at IS NULL AND read_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    category: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(500), default="")
    employee_document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("employee_documents.id", ondelete="CASCADE"), nullable=True, default=None
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
