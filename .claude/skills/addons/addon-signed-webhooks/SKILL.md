---
name: addon-signed-webhooks
description: Outgoing webhooks with HMAC signatures, Celery delivery with exponential backoff, and a delivery-attempts audit table.
---

# Add-on: Outgoing Signed Webhooks

## When to Use
Third parties need push notification of events in your system (B2B integrations, Zapier-style consumers).

## Design
- Tables: `webhook_endpoints {id, owner_id, url, secret, event_types[], is_active}` + `webhook_deliveries {id, endpoint_id, event_type, payload, status, attempts, next_attempt_at, response_code}` (append-only audit).
- Signature: `X-Webhook-Signature: t=<unix_ts>,v1=<hex hmac_sha256(secret, f"{t}.{body}")>` (Stripe scheme — consumers can verify with existing libraries). Include timestamp to kill replay (document 5-min tolerance).
- Delivery: Celery task per delivery, `autoretry_for=(httpx.HTTPError,)`, `retry_backoff=True, retry_backoff_max=3600, max_retries=8`; mark `failed` after exhaustion; manual redeliver endpoint.
- Emit: services call `services/webhooks.emit(event_type, payload_dict)` → fan out one delivery row + task per matching active endpoint.
- Secrets: per-endpoint random 32-byte (`secrets.token_hex`), shown ONCE on creation.

## Files per layer
- api: `models/webhook_endpoint.py`, `models/webhook_delivery.py`; `schemas/webhooks.py`; `repositories/webhooks.py` (cursor-paginated deliveries list); `services/webhooks.py` (emit + sign); `routers/webhooks.py` (CRUD endpoints + redeliver, owner-scoped); `tasks/webhooks.py` (deliver task).
- web: settings screen — endpoints CRUD + deliveries list (copy SessionsPage shape).

## Migration
`task makemigration -- "webhook endpoints and deliveries"`.

## Test plan
Signature verifies against a reference implementation; emit creates deliveries only for subscribed+active endpoints; retry schedule on failing mock (respx); redeliver idempotent; deliveries list cursor-paginates.
