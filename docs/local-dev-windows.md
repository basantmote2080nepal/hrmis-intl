# Local Development on Windows

Tested on Windows 11. WSL not required — everything runs native + Docker Desktop.

## Setup

```powershell
winget install OpenJS.NodeJS.LTS astral-sh.uv Task.Task
corepack enable          # provides pnpm (fallback: npm i -g pnpm@9)
# Docker Desktop from docker.com, then:
git config core.longpaths true   # RN/Expo nested paths exceed 260 chars
task setup
```

## Windows-specific gotchas (already handled, know why)

| Thing | Why |
|---|---|
| `task dev:worker` uses `--pool=solo` | Celery's prefork pool is broken on Windows. CI/Render use the default pool. |
| `.gitattributes` forces LF | CRLF checkouts would make `task contracts:check` see phantom drift. |
| `.npmrc` `node-linker=hoisted` | Metro (Expo) can't follow pnpm's symlinked store. |
| Compose ports configurable (`POSTGRES_PORT`, `REDIS_PORT` in `.env`) | Native Postgres/Redis installs squat the default ports. Keep `DATABASE_URL`/`REDIS_URL` in sync. |
| `task dev:api API_PORT=8010` | When something else owns :8000. |

## Port conflict diagnosis

```powershell
Get-NetTCPConnection -LocalPort 5432 -State Listen |
  ForEach-Object { Get-Process -Id $_.OwningProcess }
```

If a native PostgreSQL service owns 5432: set `POSTGRES_PORT=5434` (or any
free port) in `.env` and update `DATABASE_URL` to match — that's how this
repo's own `.env` was configured during development.

## Daily loop

```powershell
task dev        # Postgres + Redis containers
task dev:api    # terminal 1
task dev:web    # terminal 2
task dev:mobile # terminal 3 — scan QR with Expo Go
task check      # before every commit
```

Phone on the same Wi-Fi: set `EXPO_PUBLIC_API_URL=http://<your-LAN-IP>:8000`
in `.env` or the shell before `task dev:mobile`, and allow the port through
Windows Defender Firewall on first prompt.

## Domain additions

- `task dev` now also starts **MinIO** (console http://localhost:9001,
  minioadmin/minioadmin; buckets self-provision on API startup) and **Qdrant**
  (vector DB; dashboard http://localhost:6333/dashboard).
- **Python is pinned to 3.12** (`apps/api/.python-version`) — project pin; some
  ML wheels (onnxruntime via FlashRank) lag on the newest interpreters. `uv sync`
  fetches the right interpreter itself.
- **AI keys** (optional — everything else runs without them): set
  `GROQ_API_KEY`, `GROQ_API_KEY_2` (fallback), and `GEMINI_API_KEY` in `.env`,
  flip `AI_ENABLED=true`, run `task dev:worker` + `task dev:beat`. Read the
  sanitized-corpus warning in `.env.example` first (ADR 0004). FlashRank
  downloads its ~4 MB rerank model into `apps/api/var/flashrank/` on first chat.
- **Phone testing (Expo Go):** set BOTH `EXPO_PUBLIC_API_URL` and
  `S3_PUBLIC_ENDPOINT_URL` to your machine's LAN IP — presigned URLs are
  signed for the host in `S3_PUBLIC_ENDPOINT_URL`, so `localhost` links die
  on the phone.
- **Bootstrap admin:** `uv run python scripts/create_admin.py admin@example.com "password"`
  (from `apps/api`). Directory logins use the stub backend in dev —
  `dev.user` / `DevPassw0rd!` (see `AUTH_STUB_USERS`).
