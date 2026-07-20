"""Employee-document service — owns transactions; repository owns SQL."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models.employee_document import EmployeeDocument
from app.pagination import encode_cursor
from app.repositories.employee import EmployeeRepository
from app.repositories.employee_document import EmployeeDocumentRepository
from app.schemas.employee_document import (
    EmployeeDocumentCreate,
    EmployeeDocumentRead,
    EmployeeDocumentUpdate,
)
from app.tenancy import current_tenant_id


class EmployeeDocumentService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = EmployeeDocumentRepository(db)
        self._employees = EmployeeRepository(db)

    async def create(self, payload: EmployeeDocumentCreate) -> EmployeeDocumentRead:
        if await self._employees.get_by_id(payload.employee_id) is None:
            raise NotFoundError("Employee not found")

        version = 1
        if payload.supersedes_id is not None:
            prior = await self._repo.get_by_id(payload.supersedes_id)
            if prior is None:
                raise NotFoundError("Superseded document not found")
            # Renewal: archive the prior document so it drops out of the alert ladder.
            prior.is_archived = True
            version = prior.version + 1

        document = EmployeeDocument(
            tenant_id=current_tenant_id(self._db),
            employee_id=payload.employee_id,
            document_type=payload.document_type,
            document_number=payload.document_number,
            issue_date=payload.issue_date,
            expiry_date=payload.expiry_date,
            supersedes_id=payload.supersedes_id,
            version=version,
        )
        self._repo.add(document)
        await self._db.commit()
        await self._db.refresh(document)
        return EmployeeDocumentRead.model_validate(document)

    async def list_page(
        self, employee_id: uuid.UUID | None, cursor: str | None, limit: int
    ) -> tuple[list[EmployeeDocumentRead], str | None]:
        rows = await self._repo.list_active_page(employee_id, cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        items = [EmployeeDocumentRead.model_validate(row) for row in page]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return items, next_cursor

    async def get(self, document_id: uuid.UUID) -> EmployeeDocumentRead:
        document = await self._require(document_id)
        return EmployeeDocumentRead.model_validate(document)

    async def update(
        self, document_id: uuid.UUID, payload: EmployeeDocumentUpdate
    ) -> EmployeeDocumentRead:
        document = await self._require(document_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(document, field, value)
        await self._db.commit()
        await self._db.refresh(document)
        return EmployeeDocumentRead.model_validate(document)

    async def delete(self, document_id: uuid.UUID) -> None:
        document = await self._repo.soft_delete(document_id)
        if document is None:
            raise NotFoundError("Document not found")
        await self._db.commit()

    async def _require(self, document_id: uuid.UUID) -> EmployeeDocument:
        document = await self._repo.get_by_id(document_id)
        if document is None:
            raise NotFoundError("Document not found")
        return document
