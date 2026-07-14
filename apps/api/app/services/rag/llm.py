"""Query-time LLM client with a provider fallback chain.

All providers speak the OpenAI ``/chat/completions`` shape, so Groq and Gemini
(via its OpenAI-compat endpoint) are interchangeable. The chain is tried in
order — Groq key A → Groq key B → Gemini — failing over on transient errors
(429, 5xx, timeouts, transport errors) and on auth failures (401/403), since a
revoked key on one account must not take the assistant down. A non-auth 4xx is
a real client error and is not retried. An empty chain or an exhausted chain
raises ``ServiceUnavailableError`` (HTTP 503).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import httpx

from app.errors import ServiceUnavailableError
from app.logging import get_logger

if TYPE_CHECKING:
    from app.config import Settings

logger = get_logger(__name__)

# Status codes that mean "try the next provider" rather than "give up".
_FAILOVER_STATUS = frozenset({401, 403, 429, 500, 502, 503, 504})


@dataclass(frozen=True)
class LlmProvider:
    name: str
    base_url: str
    api_key: str
    model: str


def build_provider_chain(settings: "Settings") -> list[LlmProvider]:
    groq = settings.groq_base_url
    model = settings.groq_chat_model
    candidates = [
        LlmProvider("groq-a", groq, settings.groq_api_key, model),
        LlmProvider("groq-b", groq, settings.groq_api_key_2, model),
        LlmProvider(
            "gemini",
            settings.gemini_openai_base_url,
            settings.gemini_api_key,
            settings.gemini_chat_model,
        ),
    ]
    return [p for p in candidates if p.api_key]


class LlmClient:
    def __init__(self, providers: list[LlmProvider], timeout: float, max_tokens: int) -> None:
        self._providers = providers
        self._timeout = timeout
        self._max_tokens = max_tokens

    async def complete(
        self,
        system: str,
        user: str,
        http: httpx.AsyncClient | None = None,
        prefer: str | None = None,
    ) -> str:
        """``prefer`` rotates the named provider to the front of the chain for
        this call (e.g. Gemini first for Devanagari-script queries — its Devanagari-script is far
        stronger than Llama's); the remaining providers stay as fallbacks."""
        if not self._providers:
            raise ServiceUnavailableError("AI assistant is not configured")
        providers = self._providers
        if prefer is not None:
            preferred = [p for p in providers if p.name == prefer]
            if preferred:
                providers = preferred + [p for p in providers if p.name != prefer]
        owns_client = http is None
        client = http or httpx.AsyncClient(timeout=self._timeout)
        try:
            return await self._complete_with_chain(client, system, user, providers)
        finally:
            if owns_client:
                await client.aclose()

    async def _complete_with_chain(
        self, client: httpx.AsyncClient, system: str, user: str, providers: list[LlmProvider]
    ) -> str:
        for provider in providers:
            try:
                response = await client.post(
                    f"{provider.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {provider.api_key}"},
                    json={
                        "model": provider.model,
                        "max_tokens": self._max_tokens,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                    },
                    timeout=self._timeout,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                logger.warning("llm_provider_failover", provider=provider.name, reason=str(exc))
                continue
            if response.status_code in _FAILOVER_STATUS:
                logger.warning(
                    "llm_provider_failover", provider=provider.name, status=response.status_code
                )
                continue
            if response.status_code >= 400:
                # Non-failover 4xx (e.g. malformed request) — every provider would
                # reject it identically, so don't retry; surface as a clean 503.
                logger.error(
                    "llm_provider_client_error",
                    provider=provider.name,
                    status=response.status_code,
                    body=response.text[:500],
                )
                raise ServiceUnavailableError("AI assistant request was rejected")
            data = response.json()
            return str(data["choices"][0]["message"]["content"])
        raise ServiceUnavailableError("AI assistant is temporarily unavailable")
