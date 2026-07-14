---
name: addon-feature-flags
description: Redis-backed feature flags with percentage rollout and per-user overrides, exposed to clients through a bootstrap endpoint.
---

# Add-on: Feature Flags

## When to Use
Shipping trunk-based with unfinished features, staged rollouts, or kill switches. Start Redis-backed (below); graduate to Unleash/PostHog only when non-engineers need a flag UI.

## Design
- Redis hash per flag: `flag:{name} → {enabled: "1", rollout_pct: "25"}`; per-user override set `flag:{name}:users` (SADD user ids).
- Evaluation (`services/flags.py`): override set wins → else `enabled && (crc32(f"{name}:{user_id}") % 100 < rollout_pct)` — deterministic per user, no flapping.
- Server-side: `await flags.is_enabled("new-billing", user.id)` in services.
- Client-side: `GET /flags` returns `dict[str, bool]` evaluated for the current user (single round trip at app start); web/mobile expose `useFlag("name")` reading a TanStack query with `staleTime: 60_000`.
- Admin: CLI-first (`uv run python -m app.flags set new-billing --pct 25`) — an admin UI is YAGNI until proven otherwise.
- Fail-safe: Redis down ⇒ every flag evaluates FALSE (dark), never crashes the request.

## Files per layer
- api: `services/flags.py`, `routers/flags.py` (`flags_bootstrap`), `app/flags.py` (CLI via argparse).
- contracts: regenerate after adding the endpoint.
- web/mobile: `useFlag` helper wrapping the generated `useFlagsBootstrap` hook.

## Migration
None (Redis only). If flag configs must survive Redis loss, mirror to a `feature_flags` table later.

## Test plan
Deterministic bucketing (same user+flag → same result across calls); override beats percentage; 0/100 pct edges; Redis-down returns false without raising; bootstrap endpoint shape in contracts.
