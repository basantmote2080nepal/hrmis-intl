import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TenantMixin, TimestampMixin, uuid_pk


class Jurisdiction(enum.StrEnum):
    """The regulatory regime a legal entity operates under — drives every
    jurisdiction-conditional rule (pay channel, end-of-service scheme, metrics)."""

    MAINLAND_MOHRE = "mainland_mohre"
    DIFC = "difc"
    ADGM = "adgm"
    FREEZONE = "freezone"


class LegalEntity(Base, TimestampMixin, SoftDeleteMixin, TenantMixin):
    """A registered employer under a Company, bound to one Jurisdiction.

    The active legal entity drives the dashboard and every jurisdiction-conditional
    screen (see the Jurisdiction Rule Engine, app/services/jurisdiction.py).
    """

    __tablename__ = "legal_entities"
    __table_args__ = (
        Index(
            "ix_legal_entities_active_page",
            "tenant_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    jurisdiction: Mapped[Jurisdiction] = mapped_column(
        Enum(
            Jurisdiction,
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    trade_license_no: Mapped[str] = mapped_column(String(100), default="")
