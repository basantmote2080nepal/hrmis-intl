# ADR 0002 — Multi-tenancy via PostgreSQL Row-Level Security

- **Status:** accepted
- **Date:** 2026-07-20
- **Deciders:** Meridian HR backend team

## Context

Meridian HR is a multi-tenant SaaS: many customer organisations (tenants) share
one deployment. Every HRMIS row (employees, documents, payroll, …) belongs to
exactly one tenant, and a data leak across tenants is the single most damaging
failure this product can have.

Filtering by `tenant_id` in every repository query is the obvious approach, but
it is unenforceable — one forgotten `WHERE tenant_id = …` leaks the whole table,
and nothing in CI catches it. We want isolation that holds even when application
code forgets, and that a test can assert structurally.

Constraints from the existing starter:
- SQLAlchemy 2.0 **async** (asyncpg), one `AsyncSession` per request, services
  own their `commit()` (so a request may commit mid-flight and keep querying).
- Tests build the schema with `Base.metadata.create_all`, **not** Alembic — so
  any RLS attached only in a migration would be invisible to the test database.
- docker-compose provisions Postgres superuser `app`. **Superusers bypass RLS
  even under `FORCE ROW LEVEL SECURITY`** — RLS is silently inert if the runtime
  connects as `app`.
- Login must find a user by email **before** any tenant is known.

## Decision

**Shared database, shared schema, `tenant_id` on every tenant-owned row,
isolation enforced by PostgreSQL Row-Level Security — not by repository filters.**

1. **`TenantMixin`** (`app/models/base.py`) adds `tenant_id: Mapped[UUID]` (FK
   `tenants.id`, indexed). Every HRMIS model uses it alongside `SoftDeleteMixin`.
2. **RLS policy per tenant table:** `ENABLE` **and** `FORCE ROW LEVEL SECURITY`,
   plus one policy `tenant_isolation` with **both** `USING` and `WITH CHECK` on
   `tenant_id = current_setting('app.tenant_id')::uuid`. `WITH CHECK` blocks a
   session from writing a row belonging to another tenant, not just reading one.
3. **Single SQL source of truth** — `app/tenancy.py::rls_statements(table)` emits
   the ENABLE/FORCE/CREATE POLICY DDL. It is consumed by (a) Alembic migrations,
   (b) SQLAlchemy `after_create` DDL events so `create_all` produces identical
   RLS in tests, and (c) the CI policy test. The SQL can never drift between
   migrations and tests because there is only one copy of it.
4. **Two DB roles.** Owner `app` (superuser) runs Alembic and conftest DDL/TRUNCATE.
   Runtime role `app_rt` (non-superuser, non-owner, `LOGIN`) runs the API, Celery,
   and the behavioural tests. RLS is only real against `app_rt`; running the
   isolation tests through it means a regression fails CI instead of production.
   `DATABASE_URL` uses `app_rt`; `DATABASE_MIGRATE_URL` uses `app`.
5. **The tenant GUC is transaction-local.** `app.tenant_id` is set with
   `set_config(..., is_local => true)` (equivalent to `SET LOCAL`) so it is
   scoped to the current transaction and cleared on the pool's rollback-on-checkin.
   It is **re-armed on every transaction begin** by a SQLAlchemy `after_begin`
   session event that reads `session.info["tenant_id"]` — this survives a
   service-layer `commit()` that starts a fresh transaction mid-request.
6. **`users`, `refresh_sessions`, `tenants` are NOT RLS-enforced.** Login resolves
   a user by email before a tenant is known, so these are scoped in the service
   layer instead. `users.tenant_id` is a plain nullable column (NULL = a platform
   SuperAdmin belonging to no tenant).
7. **Tenant resolution.** The access token carries an informational `tid` claim,
   but every request re-reads `user.tenant_id` from the DB row (no stale-claim
   window). `get_tenant_db` sets `session.info["tenant_id"]` and arms the GUC on
   the transaction the identity lookup already opened.
8. **Celery.** Tenant-scoped tasks take `tenant_id: str` as the explicit first
   argument and arm the GUC before touching the DB. Beat jobs iterate active
   tenants and fan out one sub-task per tenant. No task ever runs untenanted
   against a tenant table.
9. **Migration DML rule.** DDL is never blocked by RLS. DML inside a migration
   must run **before** `FORCE` lands on that table (e.g. backfill first), or loop
   tenants arming the GUC per tenant. Recorded so RDS (where the migration role is
   the owner and subject to RLS) behaves like dev.
10. **Roles.** `UserRole` becomes the 8-value HRMIS set (SuperAdmin, HRManager,
    OpsManager, Accounts, Supervisor, PRO, Employee, ClientPortal) with a static
    `Permission` map in `app/permissions.py`. DB-driven custom roles are deferred.
11. **Field-level redaction** (e.g. Supervisor never sees salary) is done by
    selecting a different Pydantic response model in the service
    (`EmployeeRead` vs `EmployeeReadWithComp`), never by filtering in the frontend.

## Consequences

- **Positive:** cross-tenant isolation holds even when a repository forgets to
  filter; repositories drop tenant predicates entirely (RLS is ambient). A single
  structural CI test (`test_rls_policies.py`) proves every tenant table is locked
  down, catching the "new table, forgot the policy" leak at merge time.
- **Negative / trade-offs:** a mandatory non-superuser runtime role complicates
  local setup and CI; the GUC session event is subtle machinery a new contributor
  must understand before debugging "why did my query return 0 rows". `create_all`
  and Alembic must be kept in lockstep, mitigated by the shared `rls_statements`.
- **Follow-ups:** every new tenant-owned model must use `TenantMixin` and its
  migration must call `rls_statements()`; the leading column of every partial
  index becomes `tenant_id` so cursor pagination stays index-only per tenant.

## Alternatives considered

- **Repository-level `tenant_id` filters only** — rejected: one forgotten filter
  leaks a table and CI cannot detect the omission.
- **Schema-per-tenant** — rejected: thousands of schemas balloon migration time
  and connection management; cross-tenant platform queries become painful.
- **Database-per-tenant** — rejected for this stage: operationally heavy for an
  early product; revisit for large enterprise tenants demanding physical isolation.
