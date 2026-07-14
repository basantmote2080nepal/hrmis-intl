import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, uuid_pk


class RefreshSession(Base, TimestampMixin, SoftDeleteMixin):
    """One row per device login. `id` is the `sid` claim in both tokens.

    Redis key refresh:jti:{sid} holds the CURRENT refresh jti (rotation);
    `current_jti` mirrors it for Redis-loss fallback and auditability.
    """

    __tablename__ = "refresh_sessions"
    __table_args__ = (
        # Serves the cursor-paginated active-sessions query: filter on user_id
        # + deleted_at IS NULL, ORDER BY (created_at, id) DESC — Postgres scans
        # this ASC index backward. Pattern to copy for every soft-deleted,
        # cursor-paginated domain.
        Index(
            "ix_refresh_sessions_active_page",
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
    current_jti: Mapped[str] = mapped_column(String(64))
    user_agent: Mapped[str] = mapped_column(String(512), default="")
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
