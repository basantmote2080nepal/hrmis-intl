# Adding a Domain (the recipe)

Every product feature = one domain following the auth domain's shape. Work
top of this list to the bottom; test at every layer. Example domain: `projects`.

## 1. Model — `apps/api/app/models/project.py`

```python
class Project(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "projects"
    __table_args__ = (
        # Partial index serving the cursor-paginated list (see refresh_session.py)
        Index(
            "ix_projects_active_page",
            "owner_id", "created_at", "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
```

Register in `app/models/__init__.py` (Alembic autogen discovers via that import).

## 2. Migration

```bash
task makemigration -- "add projects"   # REVIEW the generated file
task migrate
uv run alembic check                   # confirm models ↔ migrations agree
```

## 3. Schemas — `apps/api/app/schemas/project.py`

Separate request/response models. `ConfigDict(from_attributes=True)` on reads.
Field constraints over hand validation.

## 4. Repository — `apps/api/app/repositories/project.py`

SQL only. Always filter `deleted_at IS NULL`. For lists, copy
`RefreshSessionRepository.list_active_page` (cursor, limit+1, `(created_at, id)`
DESC keyset).

## 5. Service — `apps/api/app/services/project.py`

Business rules + ownership checks + `commit()`. Raise `NotFoundError` /
`ConflictError` / `ForbiddenError` from `app/errors.py`.

## 6. Router — `apps/api/app/routers/project.py`

Thin. Function names are permanent API contract (`projects_list` →
`useProjectsList`). Wire in `app/main.py` `include_router`. Rate-limit writes.

## 7. Tests (API)

Copy `tests/test_sessions_pagination.py` shape: real PG+Redis, walk the cursor,
verify soft-delete filtering, ownership 404s. `uv run pytest` — gate is 80%.

## 8. Contracts

```bash
task contracts   # regenerates packages/contracts — COMMIT the diff
```

New export appears in `packages/contracts/src/generated/endpoints/projects/`.
Add the endpoint re-export to `packages/contracts/src/index.ts`.

## 9. Web — `apps/web/src/pages/`

List page: copy `SessionsPage.tsx` (infinite cursor query + optimistic
mutation). Route in `App.tsx` under `<ProtectedRoute />`. MSW component test
copied from `LoginPage.test.tsx`. Extend the Playwright spec.

## 10. Mobile — `apps/mobile/app/(app)/`

Copy `sessions.tsx`. `testID` on every interactive element. Add a Maestro flow
if the screen is on a critical path.

## Done means

`task check` green + `docs/` untouched unless behavior changed + one PR per domain.
