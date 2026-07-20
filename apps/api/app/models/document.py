import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class Document(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """A published piece of content backed by a file in object storage.

    The example content domain — copy its shape for any file-backed CRUD domain.
    `content_text` is the extracted plain text (search + AI corpus). Only
    published, unrestricted documents feed the AI corpus; `ai_indexed_at` stamps
    the last successful index (NULL = not in the corpus yet).
    """

    __tablename__ = "documents"
    __table_args__ = (
        # Serves the cursor-paginated list: ORDER BY (created_at, id) DESC over
        # deleted_at IS NULL. Postgres scans this ASC index backward. The partial
        # index pattern for every soft-deleted, cursor-paginated domain.
        Index(
            "ix_documents_active_page",
            "tenant_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    title: Mapped[str] = mapped_column(String(300), index=True)
    description: Mapped[str] = mapped_column(String(2000), default="")
    # Object-storage key (documents/<id>/<filename>) + original download metadata.
    file_key: Mapped[str] = mapped_column(String(512))
    file_name: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(150))
    size_bytes: Mapped[int] = mapped_column(default=0)
    # Extracted plain text for search + AI; empty when the type isn't extractable.
    content_text: Mapped[str] = mapped_column(Text, default="")
    # Comma-separated tags (kept simple; swap for an ARRAY/association if needed).
    tags: Mapped[str] = mapped_column(String(500), default="")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # Last successful AI index; NULL = not in the corpus. Cleared on content change.
    ai_indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
