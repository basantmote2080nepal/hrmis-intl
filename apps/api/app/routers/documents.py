"""Document endpoints — THIN: parse request, call service, shape response.

The example content domain: file-backed CRUD with cursor pagination, presigned
downloads, and content that feeds the AI corpus. Route function names become
orval hook names (documents_list → useDocumentsList).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Request, UploadFile, status

from app.config import get_settings
from app.dependencies import CurrentIdentityDep, DocumentServiceDep, DocumentsManageDep
from app.errors import BadRequestError
from app.pagination import CursorPage
from app.rate_limit import limiter
from app.schemas.document import DocumentRead, DocumentUpdate, DownloadLink

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=CursorPage[DocumentRead])
async def documents_list(
    documents: DocumentServiceDep,
    _identity: CurrentIdentityDep,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[DocumentRead]:
    items, next_cursor = await documents.list_page(cursor, limit)
    return CursorPage(items=items, next_cursor=next_cursor)


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def documents_create(
    request: Request,
    documents: DocumentServiceDep,
    _identity: DocumentsManageDep,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(min_length=1, max_length=300)],
    description: Annotated[str, Form(max_length=2000)] = "",
    tags: Annotated[str, Form(max_length=500)] = "",
) -> DocumentRead:
    data = await file.read()
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    if len(data) == 0:
        raise BadRequestError("Empty file")
    if len(data) > max_bytes:
        raise BadRequestError(f"File exceeds {get_settings().max_upload_mb} MB limit")
    return await documents.create(
        title=title,
        description=description,
        tags=tags.split(","),
        file_name=file.filename or "upload",
        content_type=file.content_type or "application/octet-stream",
        data=data,
    )


@router.get("/{document_id}", response_model=DocumentRead)
async def documents_get(
    document_id: uuid.UUID,
    documents: DocumentServiceDep,
    _identity: CurrentIdentityDep,
) -> DocumentRead:
    return await documents.get(document_id)


@router.patch("/{document_id}", response_model=DocumentRead)
async def documents_update(
    document_id: uuid.UUID,
    payload: DocumentUpdate,
    documents: DocumentServiceDep,
    _identity: DocumentsManageDep,
) -> DocumentRead:
    return await documents.update(document_id, payload)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def documents_delete(
    document_id: uuid.UUID,
    documents: DocumentServiceDep,
    _identity: DocumentsManageDep,
) -> None:
    await documents.delete(document_id)


@router.get("/{document_id}/download-link", response_model=DownloadLink)
async def documents_download_link(
    document_id: uuid.UUID,
    documents: DocumentServiceDep,
    _identity: CurrentIdentityDep,
    attachment: Annotated[bool, Query()] = False,
) -> DownloadLink:
    url = await documents.download_link(document_id, as_attachment=attachment)
    return DownloadLink(url=url)
