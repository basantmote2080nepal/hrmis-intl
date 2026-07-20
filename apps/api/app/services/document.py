"""Document service — owns transactions; storage + text extraction live here."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.logging import get_logger
from app.models.document import Document
from app.pagination import encode_cursor
from app.repositories.document import DocumentRepository
from app.schemas.document import DocumentRead, DocumentUpdate
from app.services.text_extraction import UnsupportedDocumentError, extract_text
from app.storage import get_storage_backend
from app.tenancy import current_tenant_id

logger = get_logger(__name__)


def _tags_to_csv(tags: list[str]) -> str:
    return ",".join(t.strip() for t in tags if t.strip())


class DocumentService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = DocumentRepository(db)

    async def create(
        self,
        *,
        title: str,
        description: str,
        tags: list[str],
        file_name: str,
        content_type: str,
        data: bytes,
    ) -> DocumentRead:
        document_id = uuid.uuid4()
        file_key = f"documents/{document_id}/{file_name}"
        await get_storage_backend().upload(file_key, data, content_type)

        # Best-effort text extraction — unextractable types index as empty and
        # are simply skipped by the corpus (ai_indexed_at stays NULL).
        try:
            content_text = extract_text(data, content_type)
        except UnsupportedDocumentError:
            content_text = ""
            logger.info("document_text_unextractable", content_type=content_type)

        doc = Document(
            id=document_id,
            tenant_id=current_tenant_id(self._db),
            title=title,
            description=description,
            tags=_tags_to_csv(tags),
            file_key=file_key,
            file_name=file_name,
            content_type=content_type,
            size_bytes=len(data),
            content_text=content_text,
            published_at=datetime.now(UTC),
        )
        self._repo.add(doc)
        await self._db.commit()
        await self._db.refresh(doc)
        logger.info("document_created", document_id=str(doc.id))
        return DocumentRead.from_model(doc)

    async def list_page(
        self, cursor: str | None, limit: int
    ) -> tuple[list[DocumentRead], str | None]:
        rows = await self._repo.list_active_page(cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [DocumentRead.from_model(row) for row in page]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    async def get(self, document_id: uuid.UUID) -> DocumentRead:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise NotFoundError("Document not found")
        return DocumentRead.from_model(doc)

    async def update(self, document_id: uuid.UUID, payload: DocumentUpdate) -> DocumentRead:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise NotFoundError("Document not found")
        if payload.title is not None:
            doc.title = payload.title
        if payload.description is not None:
            doc.description = payload.description
        if payload.tags is not None:
            doc.tags = _tags_to_csv(payload.tags)
        if payload.published is not None:
            doc.published_at = datetime.now(UTC) if payload.published else None
        await self._db.commit()
        await self._db.refresh(doc)
        return DocumentRead.from_model(doc)

    async def delete(self, document_id: uuid.UUID) -> None:
        doc = await self._repo.soft_delete(document_id)
        if doc is None:
            raise NotFoundError("Document not found")
        await self._db.commit()
        logger.info("document_deleted", document_id=str(document_id))

    async def download_link(self, document_id: uuid.UUID, *, as_attachment: bool) -> str:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise NotFoundError("Document not found")
        return await get_storage_backend().presigned_download_url(
            doc.file_key, doc.file_name, doc.content_type, as_attachment=as_attachment
        )
