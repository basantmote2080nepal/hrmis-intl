"""AI knowledge base endpoints — chat (local search) + summary (global search).

Tight rate limits: every call spends free-tier LLM budget.
"""

from fastapi import APIRouter, Request

from app.dependencies import AiAdminDep, AiServiceDep, CurrentIdentityDep, TenantDbDep
from app.errors import ForbiddenError
from app.pagination import CursorPage
from app.permissions import Permission, has_permission
from app.rate_limit import limiter
from app.schemas.ai import (
    ChatRequest,
    ChatResponse,
    QueryLogRead,
    SummaryRequest,
    SummaryResponse,
)
from app.schemas.common import Message
from app.schemas.data_source import SourceOption
from app.services.datasource import DataSourceService
from app.tasks.rag_index import rag_index_sync

router = APIRouter(prefix="/ai", tags=["ai"])

# The "Ask database" scope exposes connected databases — restricted to staff who
# may manage data sources. Enforced here, never on the client.
_DATABASE_PERMISSION = Permission.DATA_SOURCES_MANAGE


@router.post("/chat", response_model=ChatResponse)
@limiter.limit("5/minute")
async def ai_chat(
    request: Request, payload: ChatRequest, identity: CurrentIdentityDep, ai: AiServiceDep
) -> ChatResponse:
    if payload.scope == "database" and not has_permission(identity.user.role, _DATABASE_PERMISSION):
        raise ForbiddenError("Database questions require the data-sources permission")
    return await ai.chat(
        payload.message,
        scope=payload.scope,
        source_id=payload.source_id,
        user_id=identity.user.id,
    )


@router.get("/history", response_model=CursorPage[QueryLogRead])
async def ai_history_list(
    identity: CurrentIdentityDep,
    ai: AiServiceDep,
    cursor: str | None = None,
    limit: int = 20,
) -> CursorPage[QueryLogRead]:
    """The caller's own Ask-AI history, newest first (for re-run)."""
    items, next_cursor = await ai.list_history(identity.user.id, cursor, min(limit, 100))
    return CursorPage[QueryLogRead](items=items, next_cursor=next_cursor)


@router.delete("/history", status_code=204)
async def ai_history_clear(identity: CurrentIdentityDep, ai: AiServiceDep) -> None:
    await ai.clear_history(identity.user.id)


@router.get("/sources", response_model=list[SourceOption])
async def ai_sources_list(identity: CurrentIdentityDep, db: TenantDbDep) -> list[SourceOption]:
    """Enabled data sources for the Ask-database picker (data-sources permission)."""
    if not has_permission(identity.user.role, _DATABASE_PERMISSION):
        raise ForbiddenError("Database questions require the data-sources permission")
    sources = await DataSourceService(db).list_sources(enabled_only=True)
    return [
        SourceOption(id=s.id, name=s.name, dialect=s.dialect, is_default=s.is_default)
        for s in sources
    ]


@router.post("/summary", response_model=SummaryResponse)
@limiter.limit("5/minute")
async def ai_summary(
    request: Request, payload: SummaryRequest, identity: CurrentIdentityDep, ai: AiServiceDep
) -> SummaryResponse:
    answer = await ai.summary(payload.query)
    return SummaryResponse(answer=answer)


@router.post("/reindex", response_model=Message)
async def ai_reindex(identity: AiAdminDep) -> Message:
    # Full rebuild recreates the vector collection and re-embeds the corpus.
    # Runs on the worker; free-tier embedding throttle makes it slow.
    rag_index_sync.delay(full_rebuild=True)
    return Message(message="Full AI reindex queued.")
