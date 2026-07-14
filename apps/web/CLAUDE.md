# CLAUDE.md — apps/web

React 19.1 + TypeScript strict + Vite SPA · TanStack Query v5 · react-router v6.

## Critical Rules

- **API access ONLY via `@app/contracts` generated hooks** (`useAuthLogin`, `useUsersMe`, `useAuthSessionsListInfinite`, …). Hand-written fetch/axios calls to the API are forbidden. If a hook is missing, the API changed — run `task contracts`.
- **Tokens:** access token in memory only ([src/api/client.ts](src/api/client.ts)); refresh token is an HttpOnly cookie the browser owns. Components NEVER touch tokens — use `useAuth()` from [src/auth/AuthProvider.tsx](src/auth/AuthProvider.tsx).
- **401 handling is centralized** in the client.ts interceptor (single-flight refresh → retry). Do not add per-request retry logic.
- **Lists = cursor pagination**: `useXxxListInfinite` + `getNextPageParam: (p) => p.next_cursor ?? undefined`. Copy [src/pages/SessionsPage.tsx](src/pages/SessionsPage.tsx) — it is the reference for infinite lists AND optimistic mutations (cancel → snapshot → setQueryData → rollback in onError → invalidate in onSettled).
- **Protected screens** go under `<ProtectedRoute />` in [src/App.tsx](src/App.tsx); never guard inside components.
- Strict TS: no `any`, `consistent-type-imports` enforced by eslint.

## Testing

- **Component tests** (`src/**/*.test.tsx`): Vitest + RTL + MSW. Copy [src/pages/LoginPage.test.tsx](src/pages/LoginPage.test.tsx) — MSW intercepts the REAL generated client (no client mocking), fresh QueryClient per render, MemoryRouter wrapper, `onUnhandledRequest: 'error'`.
- **E2E** (`e2e/*.spec.ts`): Playwright boots the real API (:8020) + Vite (:5273) itself; needs `task dev` (Postgres+Redis) first. Vitest excludes `e2e/` — keep it that way.
- Selector priority: role/label > testid. `data-testid` only when semantics don't identify the element.

## Commands

```bash
pnpm --filter web dev          # Vite :5173
pnpm --filter web test         # Vitest
pnpm --filter web lint         # eslint
pnpm --filter web typecheck    # tsc --noEmit
task e2e:web                   # Playwright (real stack)
```

New feature recipe: generated hooks → page component under `src/pages/` → route in `App.tsx` → MSW component test → extend or add a Playwright spec.
