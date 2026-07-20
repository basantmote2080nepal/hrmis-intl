"""In-app notification endpoints — THIN. Any tenant reader may view/clear their
tenant's notifications. Route names are the API contract."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.dependencies import EmployeesReadDep, NotificationServiceDep
from app.pagination import CursorPage
from app.schemas.common import Message
from app.schemas.notification import NotificationRead, UnreadCount

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=CursorPage[NotificationRead])
async def notifications_list(
    notifications: NotificationServiceDep,
    _identity: EmployeesReadDep,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[NotificationRead]:
    items, next_cursor = await notifications.list_page(cursor, limit)
    return CursorPage(items=items, next_cursor=next_cursor)


@router.get("/unread-count", response_model=UnreadCount)
async def notifications_unread_count(
    notifications: NotificationServiceDep, _identity: EmployeesReadDep
) -> UnreadCount:
    return UnreadCount(unread=await notifications.unread_count())


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def notifications_mark_read(
    notification_id: uuid.UUID,
    notifications: NotificationServiceDep,
    _identity: EmployeesReadDep,
) -> None:
    await notifications.mark_read(notification_id)


@router.post("/read-all", response_model=Message)
async def notifications_mark_all_read(
    notifications: NotificationServiceDep, _identity: EmployeesReadDep
) -> Message:
    count = await notifications.mark_all_read()
    return Message(message=f"Marked {count} notifications read.")
