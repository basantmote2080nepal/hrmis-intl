import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.document import Document


class DocumentRead(BaseModel):
    """Response model — built explicitly from the ORM row (single schema, no
    input/output split, so generated clients get `tags: string[]`)."""

    id: uuid.UUID
    title: str
    description: str
    file_name: str
    content_type: str
    size_bytes: int
    tags: list[str]
    is_published: bool
    published_at: datetime | None
    ai_indexed_at: datetime | None
    created_at: datetime

    @classmethod
    def from_model(cls, doc: Document) -> "DocumentRead":
        return cls(
            id=doc.id,
            title=doc.title,
            description=doc.description,
            file_name=doc.file_name,
            content_type=doc.content_type,
            size_bytes=doc.size_bytes,
            tags=[t.strip() for t in doc.tags.split(",") if t.strip()],
            is_published=doc.published_at is not None,
            published_at=doc.published_at,
            ai_indexed_at=doc.ai_indexed_at,
            created_at=doc.created_at,
        )


class DocumentUpdate(BaseModel):
    """Editable fields on an existing document (PATCH)."""

    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    tags: list[str] | None = Field(default=None)
    # true → publish now, false → unpublish (revert to draft).
    published: bool | None = None


class DownloadLink(BaseModel):
    url: str
