"""Employee-document endpoints — THIN. Reads: EMPLOYEES_READ; writes:
DOCUMENTS_MANAGE. Route names are the API contract."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.dependencies import (
    DocumentsManageDep,
    EmployeeDocumentServiceDep,
    EmployeesReadDep,
)
from app.pagination import CursorPage
from app.rate_limit import limiter
from app.schemas.employee_document import (
    EmployeeDocumentCreate,
    EmployeeDocumentRead,
    EmployeeDocumentUpdate,
)

router = APIRouter(prefix="/employee-documents", tags=["employee-documents"])


@router.get("", response_model=CursorPage[EmployeeDocumentRead])
async def employee_documents_list(
    documents: EmployeeDocumentServiceDep,
    _identity: EmployeesReadDep,
    employee_id: Annotated[uuid.UUID | None, Query()] = None,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[EmployeeDocumentRead]:
    items, next_cursor = await documents.list_page(employee_id, cursor, limit)
    return CursorPage(items=items, next_cursor=next_cursor)


@router.post("", response_model=EmployeeDocumentRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def employee_documents_create(
    request: Request,
    payload: EmployeeDocumentCreate,
    documents: EmployeeDocumentServiceDep,
    _identity: DocumentsManageDep,
) -> EmployeeDocumentRead:
    return await documents.create(payload)


@router.get("/{document_id}", response_model=EmployeeDocumentRead)
async def employee_documents_get(
    document_id: uuid.UUID,
    documents: EmployeeDocumentServiceDep,
    _identity: EmployeesReadDep,
) -> EmployeeDocumentRead:
    return await documents.get(document_id)


@router.patch("/{document_id}", response_model=EmployeeDocumentRead)
async def employee_documents_update(
    document_id: uuid.UUID,
    payload: EmployeeDocumentUpdate,
    documents: EmployeeDocumentServiceDep,
    _identity: DocumentsManageDep,
) -> EmployeeDocumentRead:
    return await documents.update(document_id, payload)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def employee_documents_delete(
    document_id: uuid.UUID,
    documents: EmployeeDocumentServiceDep,
    _identity: DocumentsManageDep,
) -> None:
    await documents.delete(document_id)
