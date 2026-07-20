import uuid

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TenantMixin, TimestampMixin, uuid_pk


class NotificationDispatch(Base, TimestampMixin, TenantMixin):
    """Append-only idempotency ledger for the expiry engine — the whole game.

    One row per (document, ladder step, channel) already actioned. The scanner
    INSERT ... ON CONFLICT DO NOTHING against the unique key BEFORE sending, so a
    re-run (or a beat that fires twice) never double-notifies. No soft delete.
    """

    __tablename__ = "notification_dispatches"
    __table_args__ = (
        Index(
            "uq_notification_dispatches_step",
            "tenant_id",
            "employee_document_id",
            "rule_step",
            "channel",
            unique=True,
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    employee_document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employee_documents.id", ondelete="CASCADE")
    )
    # The ladder day this dispatch covers (e.g. 30, 7); 0 = the "expired" step.
    rule_step: Mapped[int] = mapped_column()
    channel: Mapped[str] = mapped_column(String(20), default="in_app")
