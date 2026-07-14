# CLAUDE.md — apps/mobile

Expo SDK 54 · React 19.1 (PINNED — see version contract) · expo-router · TypeScript strict.

## Critical Rules

- **Version contract:** SDK 54 ↔ React 19.1 ↔ RN 0.81. Never bump React or the SDK from mobile alone — it is a whole-monorepo upgrade. New Expo packages via `npx expo install <pkg>`, NEVER bare `pnpm add`.
- **Tokens:** refresh token in `expo-secure-store` only ([src/lib/auth-store.ts](src/lib/auth-store.ts)); access token in memory ([src/lib/api.ts](src/lib/api.ts)). AsyncStorage for anything security-adjacent is forbidden. Mobile refresh goes in the request BODY (`client: "mobile"`), no cookies.
- **Route groups:** `app/(auth)/` public, `app/(app)/` protected. THE auth guard + biometric foreground gate live in [app/(app)/_layout.tsx](app/(app)/_layout.tsx) — screens never guard themselves.
- **Biometric gate** ([src/lib/biometric.ts](src/lib/biometric.ts)): prompts only after >15 min backgrounded; silently skips without hardware/enrollment (simulator degrade); failure locks UI, never revokes sessions.
- **API access ONLY via `@app/contracts` hooks.** Missing hook ⇒ API changed ⇒ `task contracts`.
- **Lists:** copy [app/(app)/sessions.tsx](app/(app)/sessions.tsx) — infinite cursor query + optimistic revoke, mirrors the web SessionsPage.
- **Monorepo wiring:** root `.npmrc` `node-linker=hoisted` + [metro.config.js](metro.config.js) EXTENDS Expo's watchFolders. One lockfile only (root). Don't touch either without reading `.claude/skills/expo-mobile`.
- Maestro selectors need `testID` props — add them to every interactive element.

## Testing

- Jest (`jest-expo`) + RN Testing Library; native-module mocks live in [jest.setup.ts](jest.setup.ts) (secure-store map-backed, local-auth controllable). Copy [src/lib/__tests__/biometric.test.ts](src/lib/__tests__/biometric.test.ts) for mock-driven tests.
- Maestro flows in [.maestro/](.maestro/) — local-first (`task e2e:mobile`), not on the PR CI path.

## Commands

```bash
pnpm --filter mobile start       # Expo dev server (QR → Expo Go)
pnpm --filter mobile test        # Jest
pnpm --filter mobile lint        # eslint
pnpm --filter mobile typecheck   # tsc --noEmit
npx expo-doctor                  # health check — must stay 18/18
task e2e:mobile                  # Maestro (device/emulator + running app)
```

Physical-device note: `EXPO_PUBLIC_API_URL` must point at your machine's LAN IP, not localhost.
