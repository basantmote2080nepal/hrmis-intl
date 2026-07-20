import uuid

from sqlalchemy import Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class Company(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """A grouping of legal entities inside one tenant (e.g. a holding group).

    Plain scoped domain — copies the auth shape. RLS enforces tenant isolation;
    the service layer enforces company scoping via the user's company grants.
    """

    __tablename__ = "companies"
    __table_args__ = (
        Index(
            "ix_companies_active_page",
            "tenant_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200))
