"""Agentic RAG index sync — Celery beat task.

Orchestration only: the testable logic lives in app/services/rag/indexer.py;
this module (like all of app/tasks/*) is coverage-exempt. No subprocess — the
indexer embeds and upserts to Qdrant directly. A Redis lock keeps concurrent
beats/reindexes from colliding.
"""

import asyncio

import redis as redis_sync
from qdrant_client import AsyncQdrantClient

from app.config import get_settings
from app.logging import get_logger
from app.services.rag.embeddings import GeminiEmbedder
from app.services.rag.indexer import LOCK_KEY, AiCorpusIndexer, SyncResult
from app.services.rag.vectorstore import VectorStore
from app.tasks.celery_app import celery_app

logger = get_logger(__name__)

# Embedding throttle makes runs minutes, not hours; an hour of lock TTL is a
# generous ceiling that still self-heals if the worker dies.
_LOCK_TTL_SECONDS = 3600


async def _run(full_rebuild: bool) -> SyncResult:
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
        async with factory() as session:
            indexer = AiCorpusIndexer(session, store, embedder)
            return await indexer.full_rebuild() if full_rebuild else await indexer.sync()
    finally:
        await store.close()
        await engine.dispose()


@celery_app.task(name="rag_index_sync")
def rag_index_sync(full_rebuild: bool = False) -> None:
    settings = get_settings()
    if not settings.ai_enabled:
        return
    r = redis_sync.Redis.from_url(settings.redis_url)
    try:
        if not r.set(LOCK_KEY, "1", nx=True, ex=_LOCK_TTL_SECONDS):
            logger.info("rag_index_skipped_lock_held")
            return
        try:
            logger.info("rag_index_started", full_rebuild=full_rebuild)
            result = asyncio.run(_run(full_rebuild))
            logger.info(
                "rag_index_finished",
                indexed=result.indexed,
                removed=result.removed,
                skipped=result.skipped,
            )
        finally:
            r.delete(LOCK_KEY)
    finally:
        r.close()
