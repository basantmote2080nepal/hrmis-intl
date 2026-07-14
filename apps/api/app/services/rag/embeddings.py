"""Gemini text embeddings via the REST ``batchEmbedContents`` endpoint.

httpx (already a dependency) rather than the google SDK — keeps the surface
small and mypy-strict clean. Document embedding is batched and throttled between
batches to respect free-tier per-minute limits; query embedding is a single
un-throttled call. ``outputDimensionality`` uses Matryoshka truncation so the
vector matches the Qdrant collection size.
"""

import asyncio
from typing import Any

import httpx

from app.logging import get_logger

logger = get_logger(__name__)

# Batch/query use different task types so Gemini optimizes each embedding space.
_DOC_TASK = "RETRIEVAL_DOCUMENT"
_QUERY_TASK = "RETRIEVAL_QUERY"

# Free-tier embedding limits are per-minute — 429/5xx are transient, so back off
# and retry rather than failing a whole index run.
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


class GeminiEmbedder:
    def __init__(
        self,
        api_key: str,
        base: str,
        model: str,
        dimensions: int,
        batch_size: int,
        batch_delay_seconds: float,
        max_retries: int = 5,
        backoff_base_seconds: float = 5.0,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._dimensions = dimensions
        self._batch_size = batch_size
        self._batch_delay = batch_delay_seconds
        self._max_retries = max_retries
        self._backoff_base = backoff_base_seconds
        self._url = f"{base}/models/{model}:batchEmbedContents"

    async def embed_documents(
        self, texts: list[str], http: httpx.AsyncClient | None = None
    ) -> list[list[float]]:
        if not texts:
            return []
        owns_client = http is None
        client = http or httpx.AsyncClient(timeout=60.0)
        try:
            vectors: list[list[float]] = []
            batches = [
                texts[i : i + self._batch_size] for i in range(0, len(texts), self._batch_size)
            ]
            for index, batch in enumerate(batches):
                if index > 0:
                    await asyncio.sleep(self._batch_delay)
                vectors.extend(await self._embed_batch(client, batch, _DOC_TASK))
            return vectors
        finally:
            if owns_client:
                await client.aclose()

    async def embed_query(self, text: str, http: httpx.AsyncClient | None = None) -> list[float]:
        owns_client = http is None
        client = http or httpx.AsyncClient(timeout=60.0)
        try:
            vectors = await self._embed_batch(client, [text], _QUERY_TASK)
            return vectors[0]
        finally:
            if owns_client:
                await client.aclose()

    async def _embed_batch(
        self, client: httpx.AsyncClient, texts: list[str], task_type: str
    ) -> list[list[float]]:
        payload: dict[str, Any] = {
            "requests": [
                {
                    "model": f"models/{self._model}",
                    "content": {"parts": [{"text": text}]},
                    "taskType": task_type,
                    "outputDimensionality": self._dimensions,
                }
                for text in texts
            ]
        }
        for attempt in range(self._max_retries + 1):
            # Key travels in a header, never the URL — request URLs end up in
            # HTTP client logs (httpx INFO) and proxies; headers don't.
            response = await client.post(
                self._url, headers={"x-goog-api-key": self._api_key}, json=payload
            )
            if response.status_code in _RETRYABLE_STATUS and attempt < self._max_retries:
                wait = self._retry_wait(response, attempt)
                logger.warning(
                    "embedding_rate_limited",
                    status=response.status_code,
                    attempt=attempt + 1,
                    wait_seconds=round(wait, 1),
                )
                await asyncio.sleep(wait)
                continue
            response.raise_for_status()
            data = response.json()
            return [list(item["values"]) for item in data["embeddings"]]
        # Unreachable: the loop either returns or raises on the final attempt.
        raise RuntimeError("embedding retry loop exited without a result")

    def _retry_wait(self, response: httpx.Response, attempt: int) -> float:
        """Honor a Retry-After header when present, else exponential backoff."""
        retry_after = response.headers.get("Retry-After")
        if retry_after is not None:
            try:
                return float(retry_after)
            except ValueError:
                pass
        return self._backoff_base * (2.0**attempt)
