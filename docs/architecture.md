# Architecture

## Bird's eye

```
apps/web (React SPA)  ─┐                        ┌─ postgres  (data)
                       ├─►  apps/api (FastAPI) ─┤
apps/mobile (Expo)    ─┘         │              └─ redis     (cache, rate limits,
        ▲                        ▼                            refresh-jti, broker)
        │              apps/api worker (Celery)
        └── packages/contracts (GENERATED from the API's OpenAPI)
```

One source of truth for API shapes: **Pydantic schemas** in `apps/api/app/schemas/`.
FastAPI emits OpenAPI → orval generates TypeScript models, Zod schemas, and
TanStack Query hooks into `packages/contracts` → web and mobile import those.
Nothing API-shaped is ever hand-written on the client side.

## Request lifecycle (API)

```
request
  → CORS → SlowAPI (rate limit) → request-id middleware → secure headers
  → router   (apps/api/app/routers/…)   thin: parse, delegate, shape
  → service  (apps/api/app/services/…)  business logic, OWNS the transaction
  → repository (apps/api/app/repositories/…) SQL only, soft-delete filters
  → SQLAlchemy async session → PostgreSQL
```

Errors: raise `AppError` subclasses (`app/errors.py`) anywhere below the router;
exception handlers shape the JSON envelope. Unhandled exceptions are logged
(structlog, request-id bound) and become opaque 500s.

## Non-negotiable invariants

| Invariant | Enforced by |
|---|---|
| Cursor pagination only | `app/pagination.py` + repository pattern; no offset endpoints exist to copy |
| Soft deletes only | `SoftDeleteMixin`; repositories filter `deleted_at IS NULL`; partial index per paginated table (`models/refresh_session.py` `__table_args__`) |
| Strict typing | mypy --strict, tsc strict — CI-gated |
| Contracts generated | `task contracts:check` in CI fails on drift |
| Tests ship with features | pytest `--cov-fail-under=80` in CI |
| Layer discipline | review agents (`.claude/agents/fastapi-reviewer.md`) + CLAUDE.md rules |

## Why these shapes

- **Async SQLAlchemy + asyncpg**: one process handles many concurrent requests;
  matches FastAPI's async-first design.
- **Redis triple duty**: cache + slowapi rate-limit storage + Celery broker +
  refresh-token jti registry. One dependency, four jobs — right for the starter
  tier. Split it when scale demands.
- **Celery worker**: anything slower than ~100ms of pure CPU or any external
  call that can fail (email!) goes to a task. `app/tasks/email.py` is the model.
- **JWT + rotating refresh sessions**: stateless access tokens keep request
  auth at zero DB hits; the Redis jti pointer gives instant revocation and
  reuse detection at refresh time. See docs/auth-flows.md.

## Content domain

```
documents  ← one file-backed CRUD table (title, description, tags,
     │        content_text, published_at, ai_indexed_at)
     │
     ├── cursor-paginated list + presigned download
     ├── files in MinIO (S3 API); downloads via presigned URLs signed
     │   against S3_PUBLIC_ENDPOINT_URL
     └── published documents feed the AI corpus (content_text → chunks → Qdrant)
```

The example content domain — copy its shape for any file-backed feature.

Identity: an external directory (LDAP/AD; stub backend in dev/CI) verifies
credentials and users are JIT-provisioned; roles (admin | editor | staff) live
locally, never derived from directory groups.

## AI knowledge base pipeline

```
Ingestion — every AI_INDEX_INTERVAL_MINUTES (Celery beat, Redis-locked):
  AiCorpusIndexer: SQL diff (ai_indexed_at vs updated_at), unrestricted docs only
    → extract (pypdf → pdfplumber fallback) → chunk (paragraph-aware, ~1500 chars)
    → embed (Gemini batchEmbedContents, throttled) → upsert to Qdrant
      {kind, document_id, title, chunk_index, text} → stamp ai_indexed_at (DB clock)
    → removals: Qdrant document_ids − eligible set → delete (unlearn immediately)

Query — POST /ai/chat · /ai/summary:
  LangGraph: guard → retrieve (embed query + Qdrant top-k) → rerank (FlashRank)
    → generate (Groq A → Groq B → Gemini fallback chain)
  citations: retrieved chunk payloads → (kind, document_id) → live DB titles
```

Removals take effect on the next sync (minutes); admin `POST /ai/reindex`
recreates the Qdrant collection and re-embeds from scratch. While
`AI_EXTERNAL_MODE=true`, only sanitized/public documents may enter the corpus
(ADR 0004); restricted docs are excluded at ingestion (Qdrant has no query-time
ACL).
