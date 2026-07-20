"""Agentic RAG index sync — Celery beat task, per tenant.

Orchestration only: the testable logic lives in app/services/rag/indexer.py;
this module (like all of app/tasks/*) is coverage-exempt. The beat task
`rag_index_sync` fans out one `rag_index_tenant` sub-task per active tenant, each
running the indexer through a tenant-armed session so RLS scopes the corpus to
that tenant (ADR-0002). A per-tenant Redis lock keeps concurrent runs from
colliding.
"""

import asyncio
import uuid

import redis as redis_sync
from qdrant_client import AsyncQdrantClient
from sqlalchemy import select

from app.config import get_settings
from app.logging import get_logger
from app.models.tenant import Tenant
from app.services.rag.embeddings import GeminiEmbedder
from app.services.rag.indexer import LOCK_KEY, AiCorpusIndexer, SyncResult
from app.services.rag.vectorstore import VectorStore
from app.tasks.celery_app import celery_app
from app.tasks.tenant import tenant_session

logger = get_logger(__name__)

# Embedding throttle makes runs minutes, not hours; an hour of lock TTL is a
# generous ceiling that still self-heals if the worker dies.
_LOCK_TTL_SECONDS = 3600


async def _active_tenant_ids() -> list[uuid.UUID]:
    from app.db import create_engine, create_session_factory

    engine = create_engine()
    factory = create_session_factory(engine)
    try:
        async with factory() as session:
            stmt = select(Tenant.id).where(Tenant.is_active.is_(True), Tenant.deleted_at.is_(None))
            return list((await session.execute(stmt)).scalars().all())
    finally:
        await engine.dispose()


async def _run_for_tenant(tenant_id: uuid.UUID, full_rebuild: bool) -> SyncResult:
    settings = get_settings()
    from app.db import create_engine, create_session_factory

    engine = create_engine()
    factory = create_session_factory(engine)
    store = VectorStore(
        AsyncQdrantClient(url=settings.qdrant_url),
        collection=settings.qdrant_collection,
        dimensions=settings.embedding_dimensions,
    )
    embed_base = settings.gemini_openai_base_url.removesuffix("/openai")
    embedder = GeminiEmbedder(
        api_key=settings.gemini_api_key,
        base=embed_base,
        model=settings.gemini_embedding_model,
        dimensions=settings.embedding_dimensions,
        batch_size=settings.embedding_batch_size,
        batch_delay_seconds=settings.embedding_batch_delay_seconds,
    )
    try:
        async with tenant_session(factory, tenant_id) as session:
            indexer = AiCorpusIndexer(session, store, embedder)
            return await indexer.full_rebuild() if full_rebuild else await indexer.sync()
    finally:
        await store.close()
        await engine.dispose()


@celery_app.task(name="rag_index_sync")
def rag_index_sync(full_rebuild: bool = False) -> None:
    """Beat entry: fan out one tenant sub-task per active tenant."""
    if not get_settings().ai_enabled:
        return
    tenant_ids = asyncio.run(_active_tenant_ids())
    for tenant_id in tenant_ids:
        rag_index_tenant.delay(str(tenant_id), full_rebuild)
    logger.info("rag_index_fanned_out", tenants=len(tenant_ids), full_rebuild=full_rebuild)


@celery_app.task(name="rag_index_tenant")
def rag_index_tenant(tenant_id: str, full_rebuild: bool = False) -> None:
    settings = get_settings()
    if not settings.ai_enabled:
        return
    tid = uuid.UUID(tenant_id)
    lock_key = f"{LOCK_KEY}:{tid}"
    r = redis_sync.Redis.from_url(settings.redis_url)
    try:
        if not r.set(lock_key, "1", nx=True, ex=_LOCK_TTL_SECONDS):
            logger.info("rag_index_skipped_lock_held", tenant_id=tenant_id)
            return
        try:
            logger.info("rag_index_started", tenant_id=tenant_id, full_rebuild=full_rebuild)
            result = asyncio.run(_run_for_tenant(tid, full_rebuild))
            logger.info(
                "rag_index_finished",
                tenant_id=tenant_id,
                indexed=result.indexed,
                removed=result.removed,
                skipped=result.skipped,
            )
        finally:
            r.delete(lock_key)
    finally:
        r.close()
