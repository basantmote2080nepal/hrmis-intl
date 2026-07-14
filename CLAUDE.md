# CLAUDE.md — full-stack AI-app starter

Guidance for AI coding agents working in this repository.

## Project Overview

A reusable, runnable full-stack starter for building AI-powered products —
cloned as the starting point for a new app. A typed FastAPI ↔ React ↔ Expo
monorepo with a generated-contracts pipeline, an `auth` reference domain, one
generic `Document` domain, and an **optional AI module** (agentic RAG over your
content + multi-source text-to-SQL with exports). Monorepo:

| Path | What | Stack |
|---|---|---|
| `apps/api` | Backend API + workers | FastAPI, Python 3.12, SQLAlchemy 2.0 async, Alembic, Celery + Redis, Pydantic v2 |
| `apps/web` | Web SPA | React 19.1, TypeScript strict, Vite, TanStack Query v5, Tailwind v4 + Radix (shadcn-style) |
| `apps/mobile` | iOS + Android app | Expo SDK 54, expo-router, TypeScript strict |
| `packages/contracts` | GENERATED API types | OpenAPI → orval → Zod + TanStack Query hooks |
| `infra/` | Deploy | Render (default) + AWS Terraform (inert reference) |

Orchestration: **go-task** (`Taskfile.yml`) at root. JS workspaces via pnpm. Python via uv.

### Reference implementations (living style guides — do NOT casually change)

- **`auth`** (register/login/refresh/sessions) — the template for a plain CRUD
  domain. Every new domain copies its layer shape across all layers.
- **`Document`** — the template for a content domain that also feeds the AI
  corpus (title, body, file in object storage, published, tags).

### The optional AI module

Agentic RAG (Qdrant vector store + FlashRank rerank + a LangGraph pipeline over
your `Document` corpus) plus multi-dialect text-to-SQL over registered data
sources, with CSV/XLSX/PDF export. LLM base URLs are config, so on-prem
deployments can point at a local Ollama/vLLM (zero egress). Off by default
(`AI_ENABLED=false`) — the app boots and every non-AI path works with no API key.

## Execution Protocol (enforced)

Read and obey, in priority order:
1. `.claude/rules/blueprint.md` — the agent execution protocol
2. `.claude/rules/skills.md` — skill mandates + interim mapping
3. `.claude/rules/{python,typescript,react,common}/` — language rules
4. Per-app `CLAUDE.md` in `apps/api`, `apps/web`, `apps/mobile`

## Critical Rules (repo-wide)

- **Contracts are generated.** Change Pydantic schemas → `task contracts` → commit the regenerated `packages/contracts`. NEVER hand-edit `packages/contracts/src/generated/**` or hand-write API types in web/mobile.
- **Layer discipline (API):** router (thin) → service (logic, transactions) → repository (SQL). Never skip layers.
- **Cursor pagination only.** No offset/limit endpoints. Pattern: `app/pagination.py` + `GET /auth/sessions`.
- **Soft deletes only.** `SoftDeleteMixin` (`deleted_at`); repositories filter it. No hard `DELETE`.
- **Every soft-deleted, cursor-paginated table gets a partial index** — `__table_args__` pattern in `apps/api/app/models/refresh_session.py` (`(owner_col, created_at, id) WHERE deleted_at IS NULL`).
- **Strict types everywhere.** mypy --strict, zero `Any`; tsconfig strict, zero `any`. CI enforces.
- **Tests ship with the feature.** API coverage gate: 80%. TDD loop: `.claude/skills/tdd-workflow`.
- **Secrets:** never commit `.env`; new config goes in `app/config.py` + `.env.example` (with a safe dev default).
- **Auth tokens:** web refresh = HttpOnly SameSite=Strict cookie; mobile refresh = expo-secure-store + body. Access tokens in memory only, 15 min TTL.
- **Roles are local, identity is external** (LDAP/SSO). Authorize on the local role (Admin / Editor / Staff), never on directory group membership.
- **File storage:** documents live in object storage (MinIO/S3), served via presigned URLs — never stream bytes through the API or store blobs in Postgres.
- Definition of done = `task check` green (lint + typecheck + tests + contract drift). CI additionally runs a `security` job (gitleaks, pip-audit, pnpm audit) — never commit secrets or ignore audit failures.
- After model changes: `uv run alembic check` must report no drift (migration matches models).

## Command Translation

Copied skill docs may show `npm run X` in examples. This repo uses:

| Generic | Here |
|---|---|
| `npm test` | `task test` (all) · `uv run pytest` (api) · `pnpm --filter web test` |
| `npm run lint` | `task lint` |
| `npm run build` / typecheck | `task typecheck` |
| install JS dep | `pnpm --filter <app> add <pkg>` (mobile: `npx expo install <pkg>`) |
| install Py dep | `uv add --project apps/api <pkg>` |

## Key Commands

```bash
task setup          # bootstrap everything (deps + .env)
task dev            # Postgres + Redis + MinIO + Qdrant (Docker); app processes run natively
task dev:api        # FastAPI :8000       task dev:web   # Vite :5173
task dev:worker     # Celery (solo pool)  task dev:mobile # Expo QR
task migrate        # alembic upgrade head
task makemigration -- "message"
task contracts      # regen packages/contracts from OpenAPI
task check          # FULL GATE: lint + typecheck + test + contract drift
task e2e:web        # Playwright          task e2e:mobile # Maestro
```

API tests need live Postgres+Redis: run `task dev` first.

## Agents & Skills

Delegate to `.claude/agents/`: `planner` (before non-trivial features), `tdd-guide`, `fastapi-reviewer`, `python-reviewer`, `typescript-reviewer`, `expo-reviewer`, `database-reviewer`, `security-reviewer` (before merging auth/security changes), `e2e-runner`, `build-error-resolver`.

Skills in `.claude/skills/` — consult when working on related files:

| Files | Skill |
|---|---|
| `apps/api/**` | `fastapi-patterns`, `python-testing`, `backend-patterns`, `api-design` |
| `apps/api/alembic/**`, models | `database-migrations`, `postgres-patterns` |
| `apps/web/**` | `react-patterns`, `react-testing`, `make-interfaces-feel-better` |
| `apps/web/e2e/**` | `e2e-testing` |
| `apps/mobile/**` | `expo-mobile` |
| auth/security-touching code | `security-review` |
| any feature work | `tdd-workflow`, `verification-loop` |
| stress-testing a plan / sharpening domain terms | `grill-with-docs` (maintains `CONTEXT.md` + `docs/adr/`) |
| architecture review / refactoring hunt | `improve-codebase-architecture` (deepening candidates, HTML report) |
| turning a discussed feature into a tracked spec | `to-prd` (publishes GitHub Issue, label `ready-for-agent`) |
| opt-in capabilities | `.claude/skills/addons/*` (MFA, OAuth, offline, webhooks, …) |

## Adding a Domain

Follow `docs/adding-a-domain.md`: model → migration → repository → service → router → schema → `task contracts` → web feature → mobile feature → tests at every step. Copy the `auth` domain's shape for a plain CRUD domain, or the `Document` domain for a content domain that feeds the AI corpus. Record non-obvious architecture calls as ADRs in `docs/adr/` (see `docs/adr/0001-template.md`).
