---
name: expo-mobile
description: Expo (React Native) patterns for this monorepo — expo-router navigation, pnpm monorepo Metro config, secure token storage, biometric re-auth gating, TanStack Query on mobile, Jest + Maestro testing, and EAS build/release.
---

# Expo Mobile Patterns

Patterns for `apps/mobile`: Expo SDK 54, TypeScript strict, expo-router, TanStack Query v5, generated contracts from `@app/contracts`.

## Version Contract (do not drift)

- **Expo SDK 54** ↔ **React 19.1** ↔ **React Native 0.81** (matches the SDK current Expo Go clients run). The monorepo pins the same React everywhere (web + contracts too) so the hoisted `node_modules` holds exactly one React.
- SDK upgrades change the React/RN pair — that is a **whole-monorepo** upgrade (web + contracts peer deps), never a mobile-only bump. Flow: bump `expo`, run `npx expo install --fix`, mirror the resulting React version into web/contracts, run all gates + `npx expo-doctor`. Expo Go only runs its own SDK version — keep the project on the SDK the current store build supports.
- Always add Expo-ecosystem packages with `npx expo install <pkg>` (never bare `pnpm add`) so versions match the SDK.

## Monorepo Wiring (breaks first if wrong)

- Root `.npmrc` must contain `node-linker=hoisted`. Symlinked pnpm stores break Metro.
- Only ONE lockfile may exist (root `pnpm-lock.yaml`); a stray `apps/mobile/package-lock.json` makes `expo-doctor` fail.
- `metro.config.js` must widen watching to the workspace:

```js
const { getDefaultConfig } = require('expo/metro-config');
const path = require('path');

const projectRoot = __dirname;
const workspaceRoot = path.resolve(projectRoot, '../..');

const config = getDefaultConfig(projectRoot);
config.watchFolders = [workspaceRoot];
config.resolver.nodeModulesPaths = [
  path.resolve(projectRoot, 'node_modules'),
  path.resolve(workspaceRoot, 'node_modules'),
];
module.exports = config;
```

## Navigation (expo-router)

- File-based routes under `app/`. Two groups: `(auth)` for unauthenticated screens, `(app)` for protected screens.
- The `(app)/_layout.tsx` is the auth guard: no session → `<Redirect href="/login" />`. Never guard inside individual screens.
- Never navigate imperatively during render; use `<Redirect>` or `router.replace` in effects/handlers.

## Token Storage (security-critical)

- Refresh token: **`expo-secure-store` only** (iOS Keychain / Android Keystore). Never AsyncStorage, never module-level variables that survive logout.
- Access token: in-memory only (module singleton), wired into the axios mutator via `setApiConfig({ getAccessToken })`.
- Refresh flow is body-based: `POST /api/v1/auth/refresh` with `{ refresh_token, client: "mobile" }` — mobile never uses cookies.
- On 401 → single-flight refresh → retry original request; refresh failure → clear secure-store + reset query cache + `router.replace('/login')`.

## Biometric Re-auth Gate

Pattern in `src/lib/biometric.ts`:

1. Record timestamp on `AppState` change to `background`.
2. On return to `active`, if delta > 15 min → `LocalAuthentication.authenticateAsync()`.
3. `hasHardwareAsync()` or `isEnrolledAsync()` false → **skip silently** (simulator/dev degrade — never block on missing hardware).
4. Failed auth → send to lock screen, do NOT clear tokens (biometric gates UI, it does not revoke sessions).

## Data Fetching

- Use generated hooks from `@app/contracts` (orval + TanStack Query). Never hand-write fetch calls against the API.
- Lists use `useInfiniteQuery` with the API's cursor contract (`next_cursor`), matching web.
- Mutations follow optimistic pattern: `onMutate` cancel + snapshot, `onError` rollback, `onSettled` invalidate.
- QueryClient defaults for mobile: `refetchOnReconnect: true`, moderate `staleTime` (30s+) — cellular users pay for chatty refetch.

## Testing

- Unit: Jest + `jest-expo` preset + React Native Testing Library. Native modules (secure-store, local-authentication) get module-level mocks in `jest.setup.ts`.
- E2E: Maestro YAML flows in `.maestro/`. Local-first (`task e2e:mobile`); not on the PR-blocking CI path.
- Maestro selectors: prefer `testID` props over text matching (survives copy changes).

## Builds & Release

- Dev: `task dev:mobile` → Expo Go via QR. Native-module changes need a dev build: `npx expo run:android`.
- Release: tag `mobile-v*` → CI runs `eas build --non-interactive`; store submission is manual-gated.
- Config lives in `app.json` (identity) + `eas.json` (build profiles). Secrets go in EAS secrets, never in `app.json`.

## Checklist Before PR

- [ ] `pnpm --filter mobile lint && pnpm --filter mobile typecheck && pnpm --filter mobile test` green
- [ ] `npx expo-doctor` clean
- [ ] New Expo packages installed via `npx expo install`
- [ ] No AsyncStorage for anything security-adjacent
- [ ] New screens respect the `(auth)` / `(app)` group split
