---
name: addon-offline-first-mobile
description: Offline-first mobile with expo-sqlite local cache, a mutation outbox with background sync, and 409 conflict resolution UI. The hardest add-on — explicitly opt-in.
---

# Add-on: Offline-First Mobile (expo-sqlite)

## When to Use
ONLY when field usage without connectivity is a core requirement (inspections, delivery, rural users). This is the most expensive add-on — weeks not days. Do not enable speculatively; TanStack Query's cache already smooths flaky connections for free.

## Design
- **expo-sqlite** (not WatermelonDB: no native-module/dev-build burden, no imposed sync protocol; SDK-managed).
- **Read path**: TanStack Query persists snapshots to sqlite (`@tanstack/query-persist-client` with a small sqlite persister) → lists render instantly offline.
- **Write path — outbox**: mutations insert into a local `outbox` table `{id, op, endpoint, payload, base_version, created_at, status}` and apply optimistically to the query cache. A sync engine drains the outbox FIFO on `NetInfo` reconnect + foreground.
- **Versioning (server)**: add `version: Mapped[int]` (optimistic locking) to offline-editable models; `If-Match`-style check in the service → `ConflictError` (409) with the server row in `detail`.
- **Conflict UI**: 409 marks the outbox row `conflicted`; a "Needs attention" screen shows local vs server; user picks (server-wins default, field-merge optional). NEVER silent-merge.
- Scope discipline: offline-enable specific domains, not everything. Auth/session endpoints are always online-only.

## Files per layer
- api: `version` column + bump-on-write + 409 in services of offline domains; migration.
- mobile: `src/offline/db.ts` (schema), `src/offline/outbox.ts` (enqueue/drain), `src/offline/sync.ts` (NetInfo listener, exponential backoff), `src/offline/persister.ts`; conflict screen under `(app)/conflicts.tsx`; `@react-native-community/netinfo` via `npx expo install`.
- contracts: 409 response schema appears automatically after API change + `task contracts`.

## Migration
`task makemigration -- "version columns for offline domains"` — backfill `version=1`.

## Test plan
API: stale-version write → 409 with server state. Mobile (Jest, sqlite mocked or in-memory): outbox enqueue→drain order, retry backoff, conflict marking; reconnect drains exactly once (idempotency keys). Maestro: airplane-mode flow if emulator harness allows, else manual checklist in the PR.
