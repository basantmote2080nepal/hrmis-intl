import uuid

from sqlalchemy import ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class AiQueryLog(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """One row per Ask-AI question a user asked — powers per-user history + re-run
    (ADR 0007). SQL is stored only for text-to-SQL answers so history can show and
    re-run the exact query. Refused/flagged questions are never logged."""

    __tablename__ = "ai_query_logs"
    __table_args__ = (
        Index(
            "ix_ai_query_logs_user_page",
            "tenant_id",
            "user_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    scope: Mapped[str] = mapped_column(String(20))  # all | web | database
    source_id: Mapped[uuid.UUID | None] = mapped_column(default=None)
    question: Mapped[str] = mapped_column(String(2000))
    sql: Mapped[str | None] = mapped_column(Text, default=None)
    answer_preview: Mapped[str] = mapped_column(String(300), default="")
    row_count: Mapped[int | None] = mapped_column(default=None)
