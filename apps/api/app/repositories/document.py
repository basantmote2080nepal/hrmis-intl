import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.pagination import decode_cursor


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, document_id: uuid.UUID) -> Document | None:
        stmt = select(Document).where(Document.id == document_id, Document.deleted_at.is_(None))
        return (await self._session.execute(stmt)).scalar_one_or_none()

    def add(self, document: Document) -> None:
        self._session.add(document)

    async def list_active_page(self, cursor: str | None, limit: int) -> list[Document]:
        """Cursor page ordered (created_at DESC, id DESC); returns up to limit+1 rows."""
        stmt = select(Document).where(Document.deleted_at.is_(None))
        if cursor is not None:
            after_created, after_id = decode_cursor(cursor)
            stmt = stmt.where(
                or_(
                    Document.created_at < after_created,
                    and_(Document.created_at == after_created, Document.id < after_id),
                )
            )
        stmt = stmt.order_by(Document.created_at.desc(), Document.id.desc()).limit(limit + 1)
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_published(self) -> list[Document]:
        """All published, non-deleted documents — the AI corpus source set."""
        stmt = select(Document).where(
            Document.deleted_at.is_(None), Document.published_at.is_not(None)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def soft_delete(self, document_id: uuid.UUID) -> Document | None:
        doc = await self.get_by_id(document_id)
        if doc is None:
            return None
        doc.deleted_at = datetime.now(UTC)
        return doc
