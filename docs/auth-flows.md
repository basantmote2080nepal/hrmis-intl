# Auth Flows

## Token model

| Token | TTL | Transport (web) | Transport (mobile) | Storage |
|---|---|---|---|---|
| Access JWT | 15 min | `Authorization: Bearer` | same | memory only, both platforms |
| Refresh JWT | 7 days, rotated per use | HttpOnly Secure SameSite=Strict cookie, `Path=/api/v1/auth` | request body (`client: "mobile"`) | browser cookie jar / expo-secure-store |

Claims: `{sub: user_id, sid: session_id, jti: token_id, type, exp}`.
`refresh_sessions` DB row per device login (`id = sid`); Redis key
`refresh:jti:{sid}` holds the CURRENT jti with 7d TTL, DB mirrors it for
Redis-loss fallback.

## Login

```
POST /api/v1/auth/login {email, password, client}
  → verify password (argon2, timing-parity on unknown emails)
  → create refresh_sessions row (sid), SET refresh:jti:{sid}=jti1
  → web:    Set-Cookie refresh (HttpOnly) + access in body
  → mobile: access + refresh both in body
```

## Rotation + reuse detection

```
POST /api/v1/auth/refresh (cookie or body token, jti=J)
  session live?  ──no──► 401
  J == current jti (Redis, DB fallback)?
    yes → mint jti2, UPDATE row, SET redis=jti2 → new pair
    no  → REUSE DETECTED → soft-delete session, DEL redis → 401
```

Reuse detection is why rotation matters: a stolen refresh token dies the
moment either the thief or the victim refreshes second — the whole session is
revoked, both parties are logged out, and `refresh_reuse_detected` is logged.

## Client 401 recovery (both platforms, identical shape)

Response interceptor: 401 on a non-auth route → single-flight refresh → retry
original request once → on refresh failure clear state and surface login.
Implementations: `apps/web/src/api/client.ts`, `apps/mobile/src/lib/api.ts`.

## Logout / revocation semantics

- Logout and session-revoke soft-delete the row + DEL the Redis key: refresh
  is dead instantly.
- **Access tokens are NOT blocklisted** (deliberate tradeoff, documented):
  a logged-out access token stays technically valid up to 15 min. If a product
  needs instant access revocation, add a Redis denylist checked in
  `get_current_identity` — costs one Redis hit per request.
- Password reset revokes ALL of the user's sessions.

## CSRF posture (web)

Refresh cookie is `SameSite=Strict` + path-scoped to `/api/v1/auth` + the API
accepts only JSON bodies (no form encodings) + CORS restricts origins with
credentials. Under this combination a cross-site attacker can neither read nor
usefully send the cookie. Revisit if you ever add form-encoded endpoints or
relax SameSite.

## Biometric gate (mobile)

UI lock only — `expo-local-authentication` prompt when returning to the
foreground after >15 min backgrounded. Never touches tokens or sessions.
Degrades silently without hardware/enrollment (simulators, dev).
