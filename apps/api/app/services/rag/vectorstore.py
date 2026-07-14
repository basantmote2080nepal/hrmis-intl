"""Qdrant-backed vector store for AI corpus chunks.

One collection of chunk points; each point carries its source document identity
so retrieval hits map straight back to a citable row. Point ids are deterministic
(``uuid5(document_id, chunk_index)``) so re-indexing a document overwrites its
own points; ``upsert_document`` also deletes the document's existing points first
so a shorter re-chunk leaves nothing stale. Deletions are by document_id filter,
which is why removals take effect immediately (no GraphRAG-style rebuild).
"""

import uuid
from dataclasses import dataclass

from qdrant_client import AsyncQdrantClient, models

from app.config import get_settings
from app.logging import get_logger

logger = get_logger(__name__)

_POINT_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00cf4fc964ff")


@dataclass(frozen=True)
class ChunkPayload:
    kind: str
    document_id: uuid.UUID
    title: str
    chunk_index: int
    text: str
    # Change-detection for virtual documents (e.g. the contacts directory) that
    # have no ai_indexed_at stamp: the indexer compares the stored hash of the
    # synthesized text against the current one and skips unchanged content.
    content_hash: str | None = None
    # Source URL for crawled web pages (kind="web"); the citation links to it.
    url: str | None = None


@dataclass(frozen=True)
class RetrievedChunk:
    payload: ChunkPayload
    score: float


def _point_id(document_id: uuid.UUID, chunk_index: int) -> str:
    return str(uuid.uuid5(_POINT_NAMESPACE, f"{document_id}:{chunk_index}"))


def _to_payload(raw: dict[str, object]) -> ChunkPayload:
    url = raw.get("url")
    return ChunkPayload(
        kind=str(raw["kind"]),
        document_id=uuid.UUID(str(raw["document_id"])),
        title=str(raw["title"]),
        chunk_index=int(str(raw["chunk_index"])),
        text=str(raw["text"]),
        url=str(url) if url is not None else None,
    )


class VectorStore:
    def __init__(self, client: AsyncQdrantClient, collection: str, dimensions: int) -> None:
        self._client = client
        self._collection = collection
        self._dimensions = dimensions

    async def ensure_collection(self) -> bool:
        if await self._client.collection_exists(self._collection):
            info = await self._client.get_collection(self._collection)
            existing = info.config.params.vectors
            size = existing.size if isinstance(existing, models.VectorParams) else None
            if size is not None and size != self._dimensions:
                logger.error(
                    "vectorstore_dimension_mismatch",
                    collection=self._collection,
                    existing=size,
                    configured=self._dimensions,
                )
            return False
        await self._client.create_collection(
            self._collection,
            vectors_config=models.VectorParams(
                size=self._dimensions, distance=models.Distance.COSINE
            ),
        )
        for field in ("document_id", "kind"):
            await self._client.create_payload_index(
                self._collection, field_name=field, field_schema=models.PayloadSchemaType.KEYWORD
            )
        return True

    async def upsert_document(
        self, document_id: uuid.UUID, points: list[tuple[list[float], ChunkPayload]]
    ) -> None:
        await self._delete_by_document(document_id)
        if not points:
            return
        await self._client.upsert(
            self._collection,
            points=[
                models.PointStruct(
                    id=_point_id(document_id, payload.chunk_index),
                    vector=vector,
                    payload={
                        "kind": payload.kind,
                        "document_id": str(payload.document_id),
                        "title": payload.title,
                        "chunk_index": payload.chunk_index,
                        "text": payload.text,
                        **(
                            {"content_hash": payload.content_hash}
                            if payload.content_hash is not None
                            else {}
                        ),
                        **({"url": payload.url} if payload.url is not None else {}),
                    },
                )
                for vector, payload in points
            ],
        )

    async def delete_documents(self, ids: list[uuid.UUID]) -> None:
        for document_id in ids:
            await self._delete_by_document(document_id)

    async def _delete_by_document(self, document_id: uuid.UUID) -> None:
        await self._client.delete(
            self._collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=str(document_id)),
                        )
                    ]
                )
            ),
        )

    async def list_document_ids(
        self, exclude_kinds: frozenset[str] = frozenset()
    ) -> set[uuid.UUID]:
        """All document ids in the collection. ``exclude_kinds`` lets the beat
        indexer prune only the kinds it owns and leave others (e.g. crawled
        ``web`` pages, managed by the crawl script) untouched."""
        scroll_filter = (
            models.Filter(
                must_not=[
                    models.FieldCondition(
                        key="kind", match=models.MatchAny(any=list(exclude_kinds))
                    )
                ]
            )
            if exclude_kinds
            else None
        )
        ids: set[uuid.UUID] = set()
        offset: uuid.UUID | int | str | None = None
        while True:
            records, offset = await self._client.scroll(
                self._collection,
                scroll_filter=scroll_filter,
                limit=256,
                offset=offset,
                with_payload=["document_id"],
                with_vectors=False,
            )
            for record in records:
                payload = record.payload or {}
                if "document_id" in payload:
                    ids.add(uuid.UUID(str(payload["document_id"])))
            if offset is None:
                return ids

    async def document_ids_of_kind(self, kind: str) -> set[uuid.UUID]:
        """Document ids for a single kind — the crawl script prunes its own web
        pages that vanished from the site."""
        ids: set[uuid.UUID] = set()
        offset: uuid.UUID | int | str | None = None
        kind_filter = models.Filter(
            must=[models.FieldCondition(key="kind", match=models.MatchValue(value=kind))]
        )
        while True:
            records, offset = await self._client.scroll(
                self._collection,
                scroll_filter=kind_filter,
                limit=256,
                offset=offset,
                with_payload=["document_id"],
                with_vectors=False,
            )
            for record in records:
                payload = record.payload or {}
                if "document_id" in payload:
                    ids.add(uuid.UUID(str(payload["document_id"])))
            if offset is None:
                return ids

    async def document_hashes(self) -> dict[uuid.UUID, str]:
        """content_hash by document id, for hash-stamped virtual documents."""
        hashes: dict[uuid.UUID, str] = {}
        offset: uuid.UUID | int | str | None = None
        while True:
            records, offset = await self._client.scroll(
                self._collection,
                limit=256,
                offset=offset,
                with_payload=["document_id", "content_hash"],
                with_vectors=False,
            )
            for record in records:
                payload = record.payload or {}
                if "content_hash" in payload and "document_id" in payload:
                    hashes[uuid.UUID(str(payload["document_id"]))] = str(payload["content_hash"])
            if offset is None:
                return hashes

    async def search(
        self, vector: list[float], top_k: int, kinds: frozenset[str] | None = None
    ) -> list[RetrievedChunk]:
        """``kinds`` restricts the search to those payload kinds (scoped Ask AI —
        e.g. website-only or knowledge-base-only retrieval)."""
        query_filter = (
            models.Filter(
                must=[models.FieldCondition(key="kind", match=models.MatchAny(any=list(kinds)))]
            )
            if kinds
            else None
        )
        response = await self._client.query_points(
            self._collection,
            query=vector,
            limit=top_k,
            query_filter=query_filter,
            with_payload=True,
        )
        return [
            RetrievedChunk(payload=_to_payload(point.payload or {}), score=point.score)
            for point in response.points
        ]

    async def recreate_collection(self) -> None:
        await self._client.delete_collection(self._collection)
        await self.ensure_collection()

    async def close(self) -> None:
        await self._client.close()


_vector_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    """Process-wide singleton over the configured Qdrant server."""
    global _vector_store
    if _vector_store is None:
        settings = get_settings()
        _vector_store = VectorStore(
            AsyncQdrantClient(url=settings.qdrant_url),
            collection=settings.qdrant_collection,
            dimensions=settings.embedding_dimensions,
        )
    return _vector_store
