import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.employee_document import DocumentType


class EmployeeDocumentCreate(BaseModel):
    employee_id: uuid.UUID
    document_type: DocumentType
    document_number: str = Field(default="", max_length=100)
    issue_date: date | None = None
    expiry_date: date | None = None
    # Renewal: point at the document this one replaces (it is archived).
    supersedes_id: uuid.UUID | None = None


class EmployeeDocumentUpdate(BaseModel):
    document_number: str | None = Field(default=None, max_length=100)
    issue_date: date | None = None
    expiry_date: date | None = None
    is_archived: bool | None = None


class EmployeeDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_id: uuid.UUID
    document_type: DocumentType
    document_number: str
    issue_date: date | None
    expiry_date: date | None
    version: int
    supersedes_id: uuid.UUID | None
    is_archived: bool
    file_name: str
    created_at: datetime
