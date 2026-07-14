"""Reranker with an injected fake ranker — never downloads the ONNX model."""

import uuid
from typing import Any

from app.services.rag.rerank import Reranker
from app.services.rag.vectorstore import ChunkPayload, RetrievedChunk


def _chunk(text: str, score: float) -> RetrievedChunk:
    return RetrievedChunk(
        payload=ChunkPayload(
            kind="document", document_id=uuid.uuid4(), title="t", chunk_index=0, text=text
        ),
        score=score,
    )


class _ReverseRanker:
    """Fake FlashRank: returns passages in reverse input order."""

    def rerank(self, request: Any) -> list[dict[str, Any]]:
        return [{"id": p["id"]} for p in reversed(request.passages)]


async def test_disabled_returns_retrieval_order_capped() -> None:
    chunks = [_chunk("a", 0.9), _chunk("b", 0.8), _chunk("c", 0.7)]
    reranker = Reranker(_ReverseRanker(), enabled=False)
    result = await reranker.rerank("query", chunks, top_n=2)
    assert [c.payload.text for c in result] == ["a", "b"]


async def test_enabled_applies_ranker_order() -> None:
    chunks = [_chunk("a", 0.9), _chunk("b", 0.8), _chunk("c", 0.7)]
    reranker = Reranker(_ReverseRanker(), enabled=True, skip_devanagari=True)
    result = await reranker.rerank("query", chunks, top_n=3)
    assert [c.payload.text for c in result] == ["c", "b", "a"]


async def test_skips_reranker_for_non_latin_query() -> None:
    chunks = [_chunk("a", 0.9), _chunk("b", 0.8)]
    reranker = Reranker(_ReverseRanker(), enabled=True, skip_devanagari=True)
    result = await reranker.rerank("नेपाली प्रश्न", chunks, top_n=2)
    assert [c.payload.text for c in result] == ["a", "b"]  # retrieval order kept


async def test_empty_chunks_returns_empty() -> None:
    reranker = Reranker(_ReverseRanker(), enabled=True)
    assert await reranker.rerank("q", [], top_n=5) == []
