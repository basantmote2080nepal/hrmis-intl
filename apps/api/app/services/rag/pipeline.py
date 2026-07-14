"""Agentic RAG query pipeline (ADR 0005) — a LangGraph state machine.

Nodes: guard → retrieve → rerank → generate. A flagged query short-circuits to
the refusal without touching retrieval or the LLM. The LLM sees a numbered
context block built from the reranked chunks; the output guard appends a caveat
when nothing was retrieved. The single ``cast`` at ``ainvoke`` is the sanctioned
boundary with langgraph's loosely-typed state dict — our own signatures stay
free of ``Any``.
"""

import re
from dataclasses import dataclass
from typing import Literal, TypedDict, cast

from langgraph.graph import END, START, StateGraph

from app.logging import get_logger
from app.services.datasource import SourceCtx
from app.services.rag.embeddings import GeminiEmbedder
from app.services.rag.guardrails import (
    REFUSAL_MESSAGE,
    SYSTEM_PROMPT_CHAT,
    SYSTEM_PROMPT_SUMMARY,
    apply_output_guard,
    is_suspicious,
    parse_used_sources,
)
from app.services.rag.llm import LlmClient
from app.services.rag.rerank import Reranker
from app.services.rag.sql_agent import SqlAgent
from app.services.rag.vectorstore import RetrievedChunk, VectorStore

logger = get_logger(__name__)

Mode = Literal["chat", "summary"]
# Ask-AI scope (which corpus a question is asked against). Each maps to the
# payload kinds retrieval is restricted to; "database" additionally unlocks the
# text-to-SQL path. Scope also gates access — enforced at the router.
Scope = Literal["all", "web", "database"]

# Internal knowledge base = your indexed documents. Web pages are reachable only
# via the "web" scope; the "database" scope answers via text-to-SQL and falls
# back to document retrieval when a query can't be answered as SQL.
_KB_KINDS = frozenset({"document"})
_SCOPE_KINDS: dict[str, frozenset[str]] = {
    "all": _KB_KINDS,
    "web": frozenset({"web"}),
    "database": _KB_KINDS,
}


@dataclass(frozen=True)
class PipelineResult:
    answer: str
    chunks: list[RetrievedChunk]
    used_sql: bool
    # Transparency payload for SQL answers (ADR 0007): the executed SQL and the
    # row-capped result table the UI shows/exports. None on vector answers.
    sql: str | None = None
    result_columns: list[str] | None = None
    result_rows: list[list[str | float | int | bool | None]] | None = None


# Non-Latin (Devanagari-range) queries can be routed to a preferred provider —
# a generic multilingual hook (some chat models handle non-Latin scripts better).
_NON_LATIN = re.compile(r"[ऀ-ॿ]")


class RagState(TypedDict):
    query: str
    mode: Mode
    scope: Scope
    source_ctx: SourceCtx | None
    flagged: bool
    chunks: list[RetrievedChunk]
    answer: str
    used_sql: bool
    sql_failed: bool
    sql: str | None
    result_columns: list[str] | None
    result_rows: list[list[str | float | int | bool | None]] | None


class RagPipeline:
    def __init__(
        self,
        llm: LlmClient,
        store: VectorStore,
        embedder: GeminiEmbedder,
        reranker: Reranker,
        top_k: int,
        top_n: int,
        min_score: float = 0.0,
        devanagari_prefer: str | None = None,
        sql_agent: SqlAgent | None = None,
    ) -> None:
        self._llm = llm
        self._store = store
        self._embedder = embedder
        self._reranker = reranker
        self._top_k = top_k
        self._top_n = top_n
        self._min_score = min_score
        self._devanagari_prefer = devanagari_prefer
        # None → text-to-SQL disabled; the graph never routes to that node.
        self._sql_agent = sql_agent
        self._graph = self._build()

    def _build(self) -> object:
        graph = StateGraph(RagState)
        graph.add_node("guard", self._guard)
        graph.add_node("text_to_sql", self._text_to_sql)
        graph.add_node("retrieve", self._retrieve)
        graph.add_node("rerank", self._rerank)
        graph.add_node("generate", self._generate)
        graph.add_edge(START, "guard")
        # Injection guard runs BEFORE routing, so a malicious query is refused
        # before any LLM or SQL work. Then: flagged→END, database query→
        # text_to_sql, everything else→vector retrieval.
        graph.add_conditional_edges(
            "guard",
            self._route,
            {"blocked": END, "sql": "text_to_sql", "vector": "retrieve"},
        )
        # A SQL failure falls back to the vector path — chat never errors here.
        graph.add_conditional_edges(
            "text_to_sql",
            lambda state: "done" if state["used_sql"] else "fallback",
            {"done": END, "fallback": "retrieve"},
        )
        graph.add_edge("retrieve", "rerank")
        graph.add_edge("rerank", "generate")
        graph.add_edge("generate", END)
        return graph.compile()

    def _route(self, state: RagState) -> str:
        if state["flagged"]:
            return "blocked"
        # Database scope is SQL-FIRST: EVERY question against a connected source is
        # answered by generating a query, so the user always gets the equivalent
        # SQL + a downloadable result (ADR 0007). A generation/validation/execution
        # failure falls back to vector retrieval from the text_to_sql node, so a
        # question the schema can't answer still degrades gracefully instead of
        # erroring.
        if (
            state["scope"] == "database"
            and state["mode"] == "chat"
            and self._sql_agent is not None
            and state["source_ctx"] is not None
        ):
            return "sql"
        return "vector"

    async def _guard(self, state: RagState) -> dict[str, object]:
        if is_suspicious(state["query"]):
            return {"flagged": True, "answer": REFUSAL_MESSAGE, "chunks": []}
        return {"flagged": False}

    async def _text_to_sql(self, state: RagState) -> dict[str, object]:
        assert self._sql_agent is not None
        ctx = state["source_ctx"]
        assert ctx is not None  # guaranteed by _route
        try:
            answer = await self._sql_agent.answer(state["query"], ctx)
        except Exception as exc:  # noqa: BLE001 — any SQL failure → vector fallback
            logger.warning("ai_sql_fallback", source=ctx.name, reason=str(exc))
            return {"sql_failed": True}
        return {
            "answer": answer.text,
            "used_sql": True,
            "chunks": [],
            "sql": answer.sql,
            "result_columns": answer.columns,
            "result_rows": answer.rows,
        }

    async def _retrieve(self, state: RagState) -> dict[str, object]:
        vector = await self._embedder.embed_query(state["query"])
        kinds = _SCOPE_KINDS.get(state["scope"])
        chunks = await self._store.search(vector, self._top_k, kinds=kinds)
        # Top-k always returns k hits; anything under the similarity floor is an
        # unrelated document that would only add noise to the answer.
        chunks = [c for c in chunks if c.score >= self._min_score]
        return {"chunks": chunks}

    async def _rerank(self, state: RagState) -> dict[str, object]:
        chunks = await self._reranker.rerank(state["query"], state["chunks"], self._top_n)
        return {"chunks": chunks}

    async def _generate(self, state: RagState) -> dict[str, object]:
        chunks = state["chunks"]
        system = SYSTEM_PROMPT_CHAT if state["mode"] == "chat" else SYSTEM_PROMPT_SUMMARY
        context = "\n\n".join(
            f"[{i + 1}] {chunk.payload.title}\n{chunk.payload.text}"
            for i, chunk in enumerate(chunks)
        )
        label = "Question" if state["mode"] == "chat" else "Request"
        user = f"Context documents:\n{context or '(none found)'}\n\n{label}: {state['query']}"
        prefer = self._devanagari_prefer if _NON_LATIN.search(state["query"]) else None
        raw = await self._llm.complete(system, user, prefer=prefer)
        answer = raw
        if state["mode"] == "chat":
            # The model attributes which context documents it actually used
            # ("SOURCES: 1,3" trailer) — cite only those, so a passage that merely
            # cleared the relevance floor doesn't show up as a source. No/invalid
            # trailer → keep every retrieved chunk (pre-filtering behaviour).
            answer, used = parse_used_sources(raw)
            if used is not None:
                kept = [chunks[i - 1] for i in used if 1 <= i <= len(chunks)]
                chunks = kept
        return {
            "answer": apply_output_guard(answer, has_sources=bool(state["chunks"])),
            "chunks": chunks,
        }

    async def run(
        self,
        query: str,
        mode: Mode,
        scope: Scope = "all",
        source_ctx: SourceCtx | None = None,
    ) -> PipelineResult:
        initial: RagState = {
            "query": query,
            "mode": mode,
            "scope": scope,
            "source_ctx": source_ctx,
            "flagged": False,
            "chunks": [],
            "answer": "",
            "used_sql": False,
            "sql_failed": False,
            "sql": None,
            "result_columns": None,
            "result_rows": None,
        }
        final = cast(RagState, await self._graph.ainvoke(initial))  # type: ignore[attr-defined]
        return PipelineResult(
            answer=final["answer"],
            chunks=final["chunks"],
            used_sql=final["used_sql"],
            sql=final["sql"],
            result_columns=final["result_columns"],
            result_rows=final["result_rows"],
        )
