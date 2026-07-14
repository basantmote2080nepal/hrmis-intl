"""Cursor pagination — the ONLY pagination pattern in this codebase.

Cursor = urlsafe-b64 of "<created_at ISO>|<id>". Ordering is always
(created_at DESC, id DESC); fetch limit+1 rows to derive next_cursor.
"""

import base64
import binascii
import uuid
from datetime import datetime

from pydantic import BaseModel

from app.errors import BadRequestError


class CursorPage[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None


def encode_cursor(created_at: datetime, item_id: uuid.UUID) -> str:
    raw = f"{created_at.isoformat()}|{item_id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        created_str, id_str = raw.split("|", 1)
        return datetime.fromisoformat(created_str), uuid.UUID(id_str)
    except (ValueError, binascii.Error) as exc:
        raise BadRequestError("Invalid cursor") from exc
