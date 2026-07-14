# Using the Boilerplate — Owner's Guide

The manual for starting a new product from this repo, running the day-to-day
feature loop with an AI agent, enabling add-ons, and shipping.

## 0. One-time machine setup (per computer, not per project)

| Tool | Install | Why |
|---|---|---|
| Docker Desktop | docker.com | Postgres + Redis locally |
| Node 22 + pnpm 9 | `winget install OpenJS.NodeJS.LTS` then `corepack enable` | web, mobile, contracts |
| uv | `winget install astral-sh.uv` | Python deps (fetches Python 3.12 itself) |
| go-task | `winget install Task.Task` | the `task` command — runs everything |
| Expo Go (phone app) | app store | instant mobile testing via QR |
| Maestro (optional) | `curl -Ls "https://get.maestro.mobile.dev" \| bash` (WSL) | mobile e2e, local only |
| Android Studio (optional) | for an emulator; a physical phone + Expo Go also works | mobile testing |

Windows specifics: [local-dev-windows.md](local-dev-windows.md).

## 1. Starting a new product

```powershell
git clone <boilerplate-url> my-product
cd my-product
Remove-Item -Recurse -Force .git; git init -b main

# Ask your agent:
#   "Rename this project from app-starter to my-product"
# → package.json names, app.json (Expo slug/name/bundle ids), pyproject.toml,
#   render.yaml service names, README title.

task setup        # uv sync + pnpm install + .env from .env.example
task dev          # Postgres + Redis (Docker)
task migrate
task dev:api      # :8000  (own terminal)
task dev:web      # :5173  (own terminal)
task dev:mobile   # Expo QR (own terminal)
```

**Verify alive:** `http://localhost:8000/healthz` → `{"status":"ok",...}`,
then in the web app: register → log in → open Sessions. That auth flow IS the
reference implementation you copy for every feature.

First commit: `git add -A; git commit -m "chore: bootstrap from app-starter"`.

Also paste your two protocol documents into `.claude/rules/blueprint.md` and
`.claude/rules/skills.md` (they ship as placeholders with interim rules).

## 2. The feature loop (your entire job per project)

```
1. PLAN    describe the feature to the agent in plan mode; point it at
           docs/adding-a-domain.md and the auth domain
2. BUILD   agent works layer by layer: model → migration → repository →
           service → router → schema → task contracts → web → mobile → tests
3. VERIFY  task check     (lint + typecheck + tests + contract drift)
4. COMMIT  push — CI re-runs the same gates
```

A prompt that works:

> "Add a `projects` domain: users create/list/archive projects. Copy the shape
> of the auth domain. Cursor pagination on the list. Optimistic archive in web
> and mobile."

Rules agents already enforce (never repeat them in prompts): thin routers /
logic in services / SQL in repositories · contracts generated never hand-written ·
cursor pagination only · soft deletes only · no `any`/`Any` · tests ship with
the feature (CI fails under 80% API coverage).

## 3. The contract loop

Change a Pydantic schema → `task contracts` → regenerated TS + Zod + TanStack
Query hooks in `packages/contracts` → web and mobile typecheck against the new
reality. **Commit the regenerated files** — forget and CI's drift job fails
with instructions. Never hand-edit `packages/contracts/src/generated/**`.

## 4. Enabling add-ons

Base skeleton = email/password auth + the NFR baseline. Everything else is a
documented recipe under `.claude/skills/addons/`:

mfa-totp · magic-link · oauth-social (Google/Apple/GitHub) · offline-first-mobile ·
websockets-realtime · signed-webhooks · pii-encryption · audit-trail ·
feature-flags · gdpr-deletion · email-provider · observability (metrics + tracing)

To enable one:

> "Implement `.claude/skills/addons/addon-oauth-social/SKILL.md` for Google only."

Each skill contains design, files-per-layer, migration plan, and test plan —
the agent generates the code into your project. Enable auth-adjacent add-ons
**before** heavily customizing auth (they assume the skeleton's shape).

**Email note:** password-reset emails print to the API console in dev. Before
real users, enable `addon-email-provider`.

## 5. Shipping

**Web + API (Render — default):**
1. Push to GitHub → Render → New → Blueprint → select the repo (`render.yaml`
   defines api, worker, web static site, Postgres, Redis/Key-Value).
2. After first deploy set `CORS_ORIGINS` + `WEB_BASE_URL` to the static site's
   URL (Render generates `JWT_SECRET` itself; `SENTRY_DSN` optional).
3. Add `RENDER_DEPLOY_HOOK_API/WORKER/WEB` + `DATABASE_URL` as GitHub secrets →
   merges to `main` auto-deploy with migrations as the release step.

**Mobile (EAS):** `npx eas init` once per project → tag `mobile-v1.0.0` → CI
builds via EAS; store submission waits for manual approval (GitHub environment
`app-stores`).

**Backups:** Render managed Postgres takes daily automated backups on paid
plans — verify the plan you pick includes them, and **test a restore once**
(Dashboard → database → Recovery) before you have real users. The AWS path
already sets `backup_retention_period = 7` on RDS. Redis holds only
rebuildable state (rate limits, refresh-jti pointers, queues) — losing it
logs everyone out, nothing more; no backup needed.

**Repo settings (once, after first push):** GitHub → Settings → Branches →
protect `main`: require the CI checks (api, web, mobile, contracts-drift,
security) to pass, require PRs, block force-pushes. Dependabot PRs start
arriving weekly — merge patch/minor groups when CI is green.

**AWS upgrade path:** `infra/aws/terraform/` is a validated, inert reference.
Ignore it until Render's ceiling hurts.

## 6. When things break

| Symptom | Fix |
|---|---|
| `task dev:worker` dies on Windows | it runs `--pool=solo` by design; check Redis is up (`task dev`) |
| Login cookie not set locally | `.env` must have `COOKIE_SECURE=false` (dev only) |
| Contracts drift CI failure | `task contracts` locally, commit the diff |
| Metro can't resolve packages | `.npmrc` needs `node-linker=hoisted`; ONE lockfile only (root); fresh `pnpm install` |
| Ports 5432/6379/8000 taken | `POSTGRES_PORT`/`REDIS_PORT` in `.env` (+ URLs), `task dev:api API_PORT=8010` |
| mypy errors in models | `Mapped[]`/`mapped_column` only — never legacy `Column` |
| API tests fail instantly | they need real Postgres+Redis: `task dev` first |
| Anything else | "Run the build-error-resolver agent on this failure" |

## 7. What NOT to touch

- `packages/contracts/src/generated/**` — regenerated, never edited.
- `.claude/rules/blueprint.md` + `skills.md` — your execution protocol; edit
  deliberately, not per-feature.
- The auth domain — it's the living style guide. Changing its patterns changes
  the pattern for every future domain.
