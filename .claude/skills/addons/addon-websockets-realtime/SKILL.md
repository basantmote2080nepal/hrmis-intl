---
name: addon-websockets-realtime
description: Real-time updates over FastAPI WebSockets with Redis pub/sub fan-out and TanStack Query cache invalidation on the clients.
---

# Add-on: WebSockets Real-time

## When to Use
Live dashboards, presence, chat, collaborative lists. If "refresh every 30s" is acceptable, use TanStack `refetchInterval` instead — 10× cheaper to own.

## Design
- Endpoint `GET /api/v1/ws` (FastAPI `websocket_route`). Auth: access token as first message (`{token}`) — NOT query string (leaks into logs); validate with the existing `decode_token`, close 4401 on failure.
- Fan-out: publisher services `PUBLISH events:{user_id}` (or tenant/room channels) to Redis; each API instance runs a pub/sub listener task forwarding to its local sockets — multi-instance safe on Render/ECS.
- Message shape: `{type: "invalidate", queryKey: [...]}` — the server tells clients WHICH TanStack queries went stale; clients call `queryClient.invalidateQueries({queryKey})`. Dumb pipe, no data in the socket → no client-side merge bugs.
- Heartbeat ping/pong 30s; client reconnect with backoff + full invalidate on reconnect.

## Files per layer
- api: `app/ws.py` (connection manager + auth handshake), `app/routers/ws.py`, `services/events.py` (`publish_invalidate(user_id, query_key)`); call it from mutating services.
- web: `src/lib/realtime.ts` (WebSocket + reconnect + invalidate wiring), started in `AuthProvider` after login.
- mobile: same shape in `src/lib/realtime.ts`; pause socket when `AppState` backgrounded.
- Render note: WebSockets work on Render web services out of the box; keep `TRUST_PROXY=true`.

## Migration
None.

## Test plan
API: websocket test client (httpx/starlette TestClient) — bad token closes 4401, publish reaches subscriber, heartbeat. Web: mock WebSocket, assert `invalidateQueries` called on message + on reconnect.
