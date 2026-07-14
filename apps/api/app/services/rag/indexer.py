"""AI corpus indexer — embeds published documents into Qdrant.

Corpus membership: published, alive documents whose text extracted. Work is
recomputed from SQL each run (``ai_indexed_at`` vs ``updated_at``), so missed
beats self-heal.

Per-document: chunk → embed → upsert (the upsert deletes the doc's prior points
first, so a shorter re-chunk leaves nothing stale) → stamp ``ai_indexed_at`` and
commit. Stamping per document makes a mid-run crash resumable. Removals (deleted,
unpublished, or now-empty docs) are the set difference between Qdrant's document
ids and the eligible set, so they unlearn immediately — no full rebuild needed.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.logging import get_logger
from app.models.document import Document
from app.services.rag.chunking import chunk_text
from app.services.rag.embeddings import GeminiEmbedder
from app.services.rag.vectorstore import ChunkPayload, VectorStore

logger = get_logger(__name__)

LOCK_KEY = "rag:index:lock"

# The kind stored on every document chunk's payload.
DOCUMENT_KIND = "document"

# Crawled public-website pages (scripts/crawl_website.py) — Qdrant-only, not
# managed by this SQL-driven indexer, so excluded from its stale-prune.
WEB_KIND = "web"


@dataclass(frozen=True)
class SyncResult:
    indexed: int
    removed: int
    skipped: int


class AiCorpusIndexer:
    def __init__(self, db: AsyncSession, store: VectorStore, embedder: GeminiEmbedder) -> None:
        self._db = db
        self._store = store
        self._embedder = embedder
        self._settings = get_settings()

    async def sync(self, force: bool = False) -> SyncResult:
        created = await self._store.ensure_collection()
        # A freshly created (or wiped) collection ignores stamps this run.
        if created:
            logger.warning("rag_index_collection_created_forcing_reindex")
        force = force or created

        eligible_ids: set[uuid.UUID] = set()
        indexed = skipped = 0

        rows = (
            (
                await self._db.execute(
                    select(Document).where(
                        Document.deleted_at.is_(None),
                        Document.published_at.is_not(None),
                    )
                )
            )
            .scalars()
            .all()
        )
        for row in rows:
            text = row.content_text
            if not text:
                skipped += 1  # unextractable content → any prior points get pruned below
                continue
            is_fresh = (
                not force and row.ai_indexed_at is not None and row.ai_indexed_at >= row.updated_at
            )
            if is_fresh:
                eligible_ids.add(row.id)  # already indexed — keep it
                continue
            await self._index_document(row, text)
            indexed += 1
            eligible_ids.add(row.id)

        # Crawled web pages (kind="web") live only in Qdrant, managed by the crawl
        # script — always excluded from the prune.
        stale = await self._store.list_document_ids(exclude_kinds=frozenset({WEB_KIND}))
        stale -= eligible_ids
        await self._store.delete_documents(list(stale))

        result = SyncResult(indexed=indexed, removed=len(stale), skipped=skipped)
        logger.info("rag_index_synced", indexed=indexed, removed=len(stale), skipped=skipped)
        return result

    async def _index_document(self, row: Document, text: str) -> None:
        chunks = chunk_text(text, self._settings.rag_chunk_max_chars)
        # Prefix the title into the embedded text for better retrieval; the stored
        # payload keeps the raw chunk for the citation/answer context.
        vectors = await self._embedder.embed_documents(
            [f"# {row.title}\n\n{chunk}" for chunk in chunks]
        )
        points = [
            (
                vector,
                ChunkPayload(
                    kind=DOCUMENT_KIND,
                    document_id=row.id,
                    title=row.title,
                    chunk_index=index,
                    text=chunk,
                ),
            )
            for index, (vector, chunk) in enumerate(zip(vectors, chunks, strict=True))
        ]
        await self._store.upsert_document(row.id, points)
        # DB clock (func.now()) — updated_at is server-generated, so mixing host
        # and server clocks would make the freshness check flaky.
        await self._db.execute(
            update(Document).where(Document.id == row.id).values(ai_indexed_at=func.now())
        )
        await self._db.commit()

    async def full_rebuild(self) -> SyncResult:
        await self._store.recreate_collection()
        await self._db.execute(update(Document).values(ai_indexed_at=None))
        await self._db.commit()
        return await self.sync(force=True)
