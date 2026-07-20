import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.notification import Notification


class NotificationRead(BaseModel):
    id: uuid.UUID
    category: str
    title: str
    body: str
    employee_document_id: uuid.UUID | None
    is_read: bool
    created_at: datetime

    @classmethod
    def from_model(cls, row: Notification) -> "NotificationRead":
        return cls(
            id=row.id,
            category=row.category,
            title=row.title,
            body=row.body,
            employee_document_id=row.employee_document_id,
            is_read=row.read_at is not None,
            created_at=row.created_at,
        )


class UnreadCount(BaseModel):
    unread: int
