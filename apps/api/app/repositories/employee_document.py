import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee_document import EmployeeDocument
from app.pagination import decode_cursor


class EmployeeDocumentRepository:
    """SQL only. NO tenant_id predicate — RLS scopes every row (ADR-0002)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, document_id: uuid.UUID) -> EmployeeDocument | None:
        stmt = select(EmployeeDocument).where(
            EmployeeDocument.id == document_id, EmployeeDocument.deleted_at.is_(None)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    def add(self, document: EmployeeDocument) -> None:
        self._session.add(document)

    async def list_active_page(
        self, employee_id: uuid.UUID | None, cursor: str | None, limit: int
    ) -> list[EmployeeDocument]:
        stmt = select(EmployeeDocument).where(EmployeeDocument.deleted_at.is_(None))
        if employee_id is not None:
            stmt = stmt.where(EmployeeDocument.employee_id == employee_id)
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    EmployeeDocument.created_at < after_created,
                    and_(
                        EmployeeDocument.created_at == after_created,
                        EmployeeDocument.id < after_id,
                    ),
                )
            )
        stmt = stmt.order_by(EmployeeDocument.created_at.desc(), EmployeeDocument.id.desc()).limit(
            limit + 1
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_scannable(self) -> list[EmployeeDocument]:
        """Live, non-archived documents with an expiry — the expiry-scan source.
        RLS scopes this to the armed tenant."""
        stmt = select(EmployeeDocument).where(
            EmployeeDocument.deleted_at.is_(None),
            EmployeeDocument.is_archived.is_(False),
            EmployeeDocument.expiry_date.is_not(None),
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def soft_delete(self, document_id: uuid.UUID) -> EmployeeDocument | None:
        document = await self.get_by_id(document_id)
        if document is None:
            return None
        document.deleted_at = datetime.now(UTC)
        return document
