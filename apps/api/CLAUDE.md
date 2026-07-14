# CLAUDE.md — apps/api

FastAPI backend. Python 3.12 · SQLAlchemy 2.0 async · Alembic · Celery + Redis · Pydantic v2 · uv.

## Critical Rules

- **Layer discipline (never skip):** `routers/` (thin — parse, call service, shape response) → `services/` (business logic, OWNS transactions/`commit()`) → `repositories/` (SQL only, no commits).
- **SQLAlchemy 2.0 typing only:** `Mapped[]` + `mapped_column`. Legacy `Column` breaks mypy --strict.
- **Every model:** `TimestampMixin` + `SoftDeleteMixin` from [app/models/base.py](app/models/base.py). Repositories MUST filter `deleted_at IS NULL`. Hard DELETE is forbidden.
- **Cursor pagination only** — copy [app/pagination.py](app/pagination.py) + `RefreshSessionRepository.list_active_page`. No offset/limit.
- **Partial index per paginated table:** `__table_args__` in [app/models/refresh_session.py](app/models/refresh_session.py) — `(owner_col, created_at, id) WHERE deleted_at IS NULL`. Declare in the model (autogen picks it up); an ASC index backward-scans for the DESC keyset order.
- **Schemas:** Pydantic v2 in `schemas/`, separate request/response models, never expose `password_hash` or token internals. `response_model=` on every route.
- **Auth libs are locked:** PyJWT (not python-jose), pwdlib[argon2] (not passlib), itsdangerous for signed one-time tokens.
- **Route naming = API contract:** function names like `auth_login` become OpenAPI operationIds → orval hooks (`useAuthLogin`). Snake_case, unique, stable — renaming one is a breaking contract change.
- **New config:** field in [app/config.py](app/config.py) + entry in root `.env.example` with a safe dev default. Never `os.environ` directly.
- **Rate limits:** `@limiter.limit(...)` on auth/write-heavy routes; requires `request: Request` param.
- **Async only:** no sync DB sessions, `requests`, or blocking I/O in routes/services.

## The Auth Domain Is the Template

Copy its shape for every new domain:

| Layer | Reference file |
|---|---|
| Model | [app/models/refresh_session.py](app/models/refresh_session.py) |
| Schema | [app/schemas/auth.py](app/schemas/auth.py) |
| Repository | [app/repositories/refresh_session.py](app/repositories/refresh_session.py) |
| Service | [app/services/auth.py](app/services/auth.py) |
| Router | [app/routers/auth.py](app/routers/auth.py) |
| Task | [app/tasks/email.py](app/tasks/email.py) |
| Tests | [tests/test_sessions_pagination.py](tests/test_sessions_pagination.py) |

Token model: access JWT 15 min (stateless — logout leaves ≤15 min residual, documented tradeoff), refresh JWT 7 d rotated per use; Redis `refresh:jti:{sid}` = current jti, DB row mirrors it; presenting a stale jti revokes the whole session (reuse detection). Web refresh = HttpOnly SameSite=Strict cookie; mobile = body + secure-store.

## Testing

- Real Postgres + Redis (`task dev` first) — DB `app_test`, Redis db 1, auto-created/cleaned by [tests/conftest.py](tests/conftest.py).
- httpx `AsyncClient(ASGITransport)`; rate limiting off by default (see `test_rate_limit.py` for re-enabling).
- To intercept Celery enqueues, monkeypatch `.delay` (see `test_password_reset.py`).
- Coverage gate 80% (`--cov-fail-under=80` in pyproject) — CI enforces.

## Commands

```bash
uv run pytest                 # tests + coverage gate
uv run ruff check . --fix     # lint
uv run mypy app               # strict typecheck
task migrate                  # alembic upgrade head
task makemigration -- "msg"   # autogenerate migration (review before applying!)
uv run alembic check          # fail if models drifted from migrations
task dev:api                  # uvicorn --reload (API_PORT=8010 to override)
task dev:worker               # celery worker (solo pool on Windows)
task contracts                # after ANY schema/route change
```

After changing schemas or routes: `task contracts` and commit the regenerated `packages/contracts`.
