"""FlashRank reranking — local ONNX cross-encoder, zero external egress.

Retrieval (cosine over Gemini embeddings) is recall-oriented; the reranker
sharpens precision by scoring each candidate against the query on-device. Runs
in a thread since ONNX inference is blocking. The reranker is English-trained,
so ``rag_rerank_enabled=False`` bypasses it (returning the retrieval order) when
Devanagari-script queries degrade. The concrete ``Ranker`` is injected, so tests use a fake
and never download the model.
"""

import asyncio
import re
from pathlib import Path
from typing import Any, Protocol

from app.config import get_settings
from app.services.rag.vectorstore import RetrievedChunk

# apps/api root — cache dir is resolved relative to it, like other AI paths.
_API_ROOT = Path(__file__).resolve().parents[3]

# The default FlashRank model is English-trained and measurably DEGRADES Devanagari-script
# ordering (benchmark 2026-07-08: hit@1 dropped 6/6 → 4/6), while the
# multilingual embeddings already rank Devanagari-script correctly. Devanagari queries
# therefore keep the retrieval order. Set skip_devanagari=False after swapping
# FLASHRANK_MODEL to a multilingual one (e.g. ms-marco-MultiBERT-L-12).
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")


class _RankerLike(Protocol):
    def rerank(self, request: Any) -> list[dict[str, Any]]: ...


class Reranker:
    def __init__(self, ranker: _RankerLike, enabled: bool, skip_devanagari: bool = True) -> None:
        self._ranker = ranker
        self._enabled = enabled
        self._skip_devanagari = skip_devanagari

    async def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_n: int
    ) -> list[RetrievedChunk]:
        if not self._enabled or not chunks:
            return chunks[:top_n]
        if self._skip_devanagari and _DEVANAGARI.search(query):
            return chunks[:top_n]
        return await asyncio.to_thread(self._rerank_sync, query, chunks, top_n)

    def _rerank_sync(
        self, query: str, chunks: list[RetrievedChunk], top_n: int
    ) -> list[RetrievedChunk]:
        from flashrank import RerankRequest

        passages = [{"id": i, "text": c.payload.text} for i, c in enumerate(chunks)]
        ranked = self._ranker.rerank(RerankRequest(query=query, passages=passages))
        ordered = [chunks[int(item["id"])] for item in ranked]
        return ordered[:top_n]


_reranker: Reranker | None = None


def get_reranker() -> Reranker:  # pragma: no cover - loads the ONNX model at runtime
    global _reranker
    if _reranker is None:
        from flashrank import Ranker

        settings = get_settings()
        cache_dir = (_API_ROOT / settings.flashrank_cache_dir).resolve()
        cache_dir.mkdir(parents=True, exist_ok=True)
        ranker = Ranker(model_name=settings.flashrank_model, cache_dir=str(cache_dir))
        _reranker = Reranker(
            ranker,
            enabled=settings.rag_rerank_enabled,
            skip_devanagari=settings.rag_rerank_skip_devanagari,
        )
    return _reranker
