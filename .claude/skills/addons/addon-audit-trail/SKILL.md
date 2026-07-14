---
name: addon-audit-trail
description: Append-only audit log of who changed what — service-layer emission into an audit_log table with request-id correlation.
---

# Add-on: Audit Trail

## When to Use
Compliance (SOC2/HIPAA-adjacent), B2B admin visibility, or "who deleted that?" support tickets. Choose append-only table over `sqlalchemy-continuum` (simpler, no ORM magic, queryable, works with soft deletes).

## Design
- Table `audit_log {id, actor_id, action, entity_type, entity_id, before jsonb, after jsonb, request_id, ip, created_at}` — INSERT only; no update/delete endpoints exist, no SoftDeleteMixin.
- Emission at the SERVICE layer (not DB triggers, not middleware): `services/audit.py::record(actor, action, entity, before=None, after=None)` called inside the same transaction as the change → atomic with the mutation.
- `before/after` are `model_dump()` snapshots of the Pydantic READ schema (never raw ORM rows — keeps password_hash etc. out by construction).
- `request_id` from `structlog.contextvars.get_contextvars()` — correlates audit rows with logs.
- Read side: `GET /audit` (admin-scoped when RBAC exists; owner-scoped otherwise), cursor-paginated, filter by entity_type/entity_id.
- Retention: beat task purging rows older than `AUDIT_RETENTION_DAYS` (default 365) — the beat_schedule stub in `tasks/celery_app.py` finally gets an entry.

## Files per layer
- api: `models/audit_log.py`, `schemas/audit.py`, `repositories/audit.py` (insert + cursor list), `services/audit.py`, `routers/audit.py`, `tasks/retention.py`; `record()` calls added to mutating services (start with auth: password reset, session revoke).
- web: read-only audit table screen (copy SessionsPage list shape).

## Migration
`task makemigration -- "audit log"` + index `(entity_type, entity_id, created_at)`.

## Test plan
Mutation writes exactly one audit row in-transaction (rollback test: failed mutation → no row); snapshots use read-schema keys only; request_id populated; cursor pagination walk; retention task deletes only expired rows.
