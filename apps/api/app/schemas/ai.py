import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# A citation is one of: a document (opened via its download link), a crawled
# public-website page (opened via its external ``url``), or a live text-to-SQL
# answer attributed to the queried data source.
CitationKind = Literal["document", "web", "database"]

# Which corpus a question is asked against. "all" = your document knowledge base,
# "web" = the crawled public website, "database" = a registered data source
# (editors/admins only — enforced at the router).
AiScope = Literal["all", "web", "database"]

# Which engine produced the answer, surfaced in the accuracy panel.
AnswerEngine = Literal["knowledge_base", "website", "database"]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    scope: AiScope = "all"
    # Which registered data source to query (database scope); None = the default.
    source_id: uuid.UUID | None = None


class Citation(BaseModel):
    kind: CitationKind
    document_id: uuid.UUID
    title: str
    # Set for kind="web": the source page URL the frontend opens in a new tab.
    url: str | None = None


class AnswerMetrics(BaseModel):
    """Minimal, honest signal of how well-grounded an answer is (accuracy panel)."""

    engine: AnswerEngine
    grounded: bool  # were any sources found to answer from?
    sources: int  # citations returned
    retrieved: int  # passages the answer actually drew from (LLM-attributed)
    # Top cosine similarity of the retrieved chunks (0–1); None for a live SQL answer.
    confidence: float | None = None


class SqlResult(BaseModel):
    """Row-capped result table for a text-to-SQL answer (transparency/export)."""

    columns: list[str]
    rows: list[list[str | float | int | bool | None]]


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    metrics: AnswerMetrics
    # Set only for text-to-SQL answers: the executed SQL and its result table.
    sql: str | None = None
    result: SqlResult | None = None


class QueryLogRead(BaseModel):
    """One past Ask-AI question for the history drawer (own rows only)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    scope: AiScope
    question: str
    sql: str | None
    answer_preview: str
    row_count: int | None
    created_at: datetime


class SummaryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)


class SummaryResponse(BaseModel):
    answer: str
