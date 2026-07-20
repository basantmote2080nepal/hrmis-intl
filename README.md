# Meridian HR

An HRMIS SaaS for UAE clients (mainland/MOHRE, free zones, DIFC/ADGM), built on a
reusable full-stack starter. A typed
**FastAPI ↔ React ↔ Expo** monorepo with a generated-contracts pipeline, an
`auth` reference domain, a generic `Document` domain, and an **optional AI
module** (agentic RAG over your documents + multi-source text-to-SQL with
exports). Clone it, rename it, and start shipping features.

## What's in the box

| Layer | Stack |
|---|---|
| `apps/api` | FastAPI · Python 3.12 · SQLAlchemy 2.0 async · Alembic · Celery + Redis · Pydantic v2 · uv |
| `apps/web` | React 19 · TypeScript strict · Vite · TanStack Query v5 · Tailwind v4 + Radix |
| `apps/mobile` | Expo SDK 54 · expo-router · TypeScript strict |
| `packages/contracts` | **Generated** — OpenAPI → orval → Zod + TanStack Query hooks |
| `infra/` | Render blueprint (default) + AWS Terraform (inert reference) |

**Domains included:**
- **auth** — register / login / refresh / sessions (the CRUD reference domain).
- **documents** — file-backed CRUD (object storage + presigned downloads) that
  also feeds the AI corpus. The template for a content domain.
- **ai** (optional, off by default) — Ask AI over your documents (RAG: Qdrant +
  FlashRank rerank + LangGraph pipeline), Ask a crawled website, and Ask a
  registered database (guarded multi-dialect text-to-SQL with CSV/XLSX/PDF export).

Everything is strict-typed (mypy `--strict`, tsconfig strict, zero `any`/`Any`),
cursor-paginated, soft-deleted, and tested (API coverage gate 80%).

## Quick start

Prerequisites: Docker, Node 22 + pnpm 9 (`corepack enable`), [uv](https://docs.astral.sh/uv/),
and [go-task](https://taskfile.dev). Details: [docs/USING.md](docs/USING.md).

```bash
task setup            # uv sync + pnpm install + .env from .env.example
task dev              # Postgres + Redis + MinIO + Qdrant (Docker)
task migrate          # apply the baseline migration

# each in its own terminal:
task dev:api          # FastAPI on :8000
task dev:web          # Vite on :5173
task dev:mobile       # Expo QR

# create an admin and log in
cd apps/api && uv run python scripts/create_admin.py admin@example.com "S3cure-Passw0rd"
```

Open http://localhost:5173 → log in → the auth flow (Home / Documents / Profile /
Sessions) is the reference you copy for every feature.

### Optional demo content + AI

```bash
task seed:demo        # a few sample documents
task seed:sample-db   # a bundled SQLite database registered as an Ask-database source
```

The AI module is **off by default** (`AI_ENABLED=false`) — the app boots and
every non-AI path works with no API key. To turn it on, set `AI_ENABLED=true`
and provide LLM + embedding keys (or point the `*_BASE_URL` settings at a local
Ollama/vLLM for a zero-egress deployment) — see the AI section of
[.env.example](.env.example).

## Make it yours

1. Rename: ask your agent *"Rename this project from `app-starter` to `my-product`"*
   (updates `package.json` names, `app.json` Expo ids, `pyproject.toml`, README).
2. Paste your execution protocol into `.claude/rules/blueprint.md` and
   `.claude/rules/skills.md` (they ship as placeholders with interim rules).
3. Add your first domain by copying the `auth` shape — see
   [docs/adding-a-domain.md](docs/adding-a-domain.md).

Full guide: [docs/USING.md](docs/USING.md).

## The two loops that run the project

- **Feature loop:** model → migration → repository → service → router → schema →
  `task contracts` → web → mobile → tests. Then `task check` (lint + typecheck +
  tests + contract drift) — the only definition of done.
- **Contract loop:** change a Pydantic schema → `task contracts` → regenerated TS
  + Zod + hooks in `packages/contracts` → web/mobile typecheck against the new
  reality. Commit the regenerated files; never hand-edit `src/generated/**`.

## Docs

- [docs/USING.md](docs/USING.md) — start a product, the feature loop, add-ons, shipping.
- [docs/adding-a-domain.md](docs/adding-a-domain.md) — the layer-by-layer domain recipe.
- [docs/architecture.md](docs/architecture.md) — system + AI pipeline overview.
- [docs/auth-flows.md](docs/auth-flows.md) — token model, rotation, reuse detection.
- [docs/local-dev-windows.md](docs/local-dev-windows.md) — Windows quirks (ports, uv/task PATH).
- [docs/adr/0001-template.md](docs/adr/0001-template.md) — ADR template for recording decisions.
- [CONTEXT.md](CONTEXT.md) — domain glossary skeleton (fill in as you name things).
- [CLAUDE.md](CLAUDE.md) — the rules AI coding agents must follow in this repo.

## AI agent tooling

`.claude/` ships review/workflow agents (planner, tdd-guide, fastapi-reviewer,
security-reviewer, …), skills, language rules, and hooks (post-edit lint/type
checks, session memory). They apply automatically when you work with an agent.

## License

Add your own license file before publishing.
