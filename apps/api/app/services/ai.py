"""AI query service — thin wrapper over the agentic RAG pipeline.

The pipeline (embed → retrieve from Qdrant → rerank → generate with the LLM
fallback chain) is a process-wide singleton, compiled once. This service only
gates on ``ai_enabled``, runs the pipeline, and resolves retrieved chunks to
live document citations (deleted docs drop out).
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.errors import ServiceUnavailableError
from app.models.ai_query_log import AiQueryLog
from app.pagination import encode_cursor
from app.repositories.ai_query_log import AiQueryLogRepository
from app.repositories.document import DocumentRepository
from app.schemas.ai import (
    AiScope,
    AnswerEngine,
    AnswerMetrics,
    ChatResponse,
    Citation,
    QueryLogRead,
    SqlResult,
)
from app.services.datasource import DataSourceService, SourceCtx
from app.services.rag.embeddings import GeminiEmbedder
from app.services.rag.indexer import WEB_KIND
from app.services.rag.llm import LlmClient, build_provider_chain
from app.services.rag.pipeline import RagPipeline
from app.services.rag.rerank import get_reranker
from app.services.rag.sql_agent import SqlAgent
from app.services.rag.vectorstore import RetrievedChunk, get_vector_store
from app.tenancy import current_tenant_id

# Synthetic citation id for a live text-to-SQL answer (no document to cite).
_SQL_DOC_NS = uuid.uuid5(uuid.NAMESPACE_URL, "app-starter:database")

_pipeline: RagPipeline | None = None


def get_pipeline() -> RagPipeline:
    """Process-wide RAG pipeline — wires the LLM chain, embedder, vector store,
    and reranker, and compiles the LangGraph once."""
    global _pipeline
    if _pipeline is None:
        settings = get_settings()
        llm = LlmClient(
            build_provider_chain(settings),
            timeout=settings.llm_timeout_seconds,
            max_tokens=settings.llm_max_tokens,
        )
        # Embeddings use Gemini's native REST base (…/v1beta), not the
        # OpenAI-compat (…/v1beta/openai) path the chat models use.
        embed_base = settings.gemini_openai_base_url.removesuffix("/openai")
        embedder = GeminiEmbedder(
            api_key=settings.gemini_api_key,
            base=embed_base,
            model=settings.gemini_embedding_model,
            dimensions=settings.embedding_dimensions,
            batch_size=settings.embedding_batch_size,
            batch_delay_seconds=settings.embedding_batch_delay_seconds,
        )
        # Text-to-SQL over registered data sources. Shares the LLM chain; the
        # per-request SourceCtx supplies schema and engine.
        sql_agent = (
            SqlAgent(llm, row_limit=settings.ai_sql_row_limit) if settings.ai_sql_enabled else None
        )
        _pipeline = RagPipeline(
            llm=llm,
            store=get_vector_store(),
            embedder=embedder,
            reranker=get_reranker(),
            top_k=settings.rag_retrieval_top_k,
            top_n=settings.rag_rerank_top_n,
            min_score=settings.rag_min_score,
            devanagari_prefer="gemini" if settings.rag_devanagari_prefer_gemini else None,
            sql_agent=sql_agent,
        )
    return _pipeline


class AiService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    def _ensure_enabled(self) -> None:
        if not get_settings().ai_enabled:
            raise ServiceUnavailableError("AI assistant is disabled")

    async def chat(
        self,
        message: str,
        scope: AiScope = "all",
        source_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
    ) -> ChatResponse:
        self._ensure_enabled()
        source_ctx: SourceCtx | None = None
        if scope == "database" and get_settings().ai_sql_enabled:
            # Resolve the picked (or default) data source; a misconfigured
            # registry surfaces as a clean 503, not a silent vector answer.
            source_ctx = await DataSourceService(self._db).resolve_ctx(source_id)
        try:
            result = await get_pipeline().run(
                message, mode="chat", scope=scope, source_ctx=source_ctx
            )
        finally:
            if source_ctx is not None:
                source_ctx.engine.dispose()
        if result.used_sql:
            # A live text-to-SQL answer has no document to cite — attribute it
            # to the queried data source with a single synthetic citation.
            source_name = source_ctx.name if source_ctx else "Database"
            citations = [
                Citation(
                    kind="database",
                    document_id=uuid.uuid5(_SQL_DOC_NS, "sql-answer"),
                    title=f"{source_name} (live query)",
                )
            ]
        else:
            citations = await self._citations(result.chunks)

        response = ChatResponse(
            answer=result.answer,
            citations=citations,
            metrics=_metrics(scope, result.chunks, citations),
            sql=result.sql,
            result=(
                SqlResult(columns=result.result_columns, rows=result.result_rows)
                if result.result_columns is not None and result.result_rows is not None
                else None
            ),
        )
        # History — log the answered question (best-effort) so the user can re-run
        # it. A flagged query still has an answer but no sources; we log it too.
        if user_id is not None:
            row_count = len(result.result_rows) if result.result_rows is not None else None
            self._db.add(
                AiQueryLog(
                    tenant_id=current_tenant_id(self._db),
                    user_id=user_id,
                    scope=scope,
                    source_id=source_ctx.source_id if source_ctx else None,
                    question=message,
                    sql=result.sql,
                    answer_preview=result.answer[:300],
                    row_count=row_count,
                )
            )
            await self._db.commit()
        return response

    async def list_history(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> tuple[list[QueryLogRead], str | None]:
        rows = await AiQueryLogRepository(self._db).list_page(user_id, cursor, limit)
        has_more = len(rows) > limit
        page = rows[:limit]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return [QueryLogRead.model_validate(r) for r in page], next_cursor

    async def clear_history(self, user_id: uuid.UUID) -> None:
        await AiQueryLogRepository(self._db).clear_for_user(user_id)
        await self._db.commit()

    async def summary(self, query: str) -> str:
        self._ensure_enabled()
        result = await get_pipeline().run(query, mode="summary")
        return result.answer

    async def _citations(self, chunks: list[RetrievedChunk]) -> list[Citation]:
        """Unique document_id in retrieval order → citations. Document chunks
        resolve to a live title (deleted docs drop out); crawled web pages cite
        straight from the payload (url + title, no DB row)."""
        repo = DocumentRepository(self._db)
        seen: set[uuid.UUID] = set()
        citations: list[Citation] = []
        for chunk in chunks:
            document_id = chunk.payload.document_id
            if document_id in seen:
                continue
            seen.add(document_id)
            if chunk.payload.kind == WEB_KIND:
                citations.append(
                    Citation(
                        kind="web",
                        document_id=document_id,
                        title=chunk.payload.title,
                        url=chunk.payload.url,
                    )
                )
                continue
            row = await repo.get_by_id(document_id)
            if row is not None:
                citations.append(
                    Citation(kind="document", document_id=document_id, title=row.title)
                )
        return citations


_SCOPE_ENGINE: dict[str, AnswerEngine] = {
    "web": "website",
    "database": "database",
    "all": "knowledge_base",
}


def _metrics(
    scope: AiScope, chunks: list[RetrievedChunk], citations: list[Citation]
) -> AnswerMetrics:
    """Honest accuracy signal for the answer: which engine, how grounded, top
    similarity. A live SQL answer has no retrieval score (confidence None)."""
    top = max((c.score for c in chunks), default=None)
    return AnswerMetrics(
        engine=_SCOPE_ENGINE[scope],
        grounded=bool(citations),
        sources=len(citations),
        retrieved=len(chunks),
        confidence=round(top, 3) if top is not None else None,
    )
