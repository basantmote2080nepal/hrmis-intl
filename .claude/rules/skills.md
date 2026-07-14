# AI AGENT SKILLS (owner's canonical skills doc)

<!-- TODO(owner): paste your "AI AGENT SKILLS" document (SKILL 1-7) here, verbatim:
     1 FastAPI layering · 2 Pydantic v2 strict schemas · 3 async SQLAlchemy 2.0
     4 Pydantic→Zod bridge · 5 auth/security · 6 Celery · 7 TanStack Query.
     Agents treat this file as ENFORCED rules. Until pasted, the equivalent coverage
     lives in the skill files below — use them. -->

## Interim mapping (active until the owner's document replaces this file)

| Owner skill | Enforced by |
|---|---|
| 1 FastAPI layering | `.claude/skills/fastapi-patterns`, `.claude/rules/python/fastapi.md` |
| 2 Pydantic v2 strict schemas | `.claude/skills/fastapi-patterns` (schemas section) |
| 3 Async SQLAlchemy 2.0 | `.claude/skills/fastapi-patterns`, `.claude/skills/database-migrations` |
| 4 Pydantic→Zod bridge | `packages/contracts` pipeline — `task contracts`, never hand-write API types |
| 5 Auth/security | `.claude/skills/security-review`, `.claude/rules/python/security.md`, auth domain as reference |
| 6 Celery | `apps/api/app/tasks/` demo task as pattern |
| 7 TanStack Query | `.claude/skills/react-patterns`, `.claude/skills/expo-mobile` |
