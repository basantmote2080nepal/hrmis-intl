---
name: addon-magic-link
description: Passwordless email login — signed one-time links using the existing itsdangerous + email-backend machinery.
---

# Add-on: Magic Link Login

## When to Use
Consumer product where password friction hurts signup conversion. Requires [[addon-email-provider]] in production.

## Design
- Reuses the password-reset machinery wholesale: `itsdangerous URLSafeTimedSerializer` with salt `"magic-link"`, max_age 900 (15 min).
- `POST /auth/magic-link {email}` → ALWAYS 200 (anti-enumeration, same as forgot-password) → Celery task emails `{WEB_BASE_URL}/magic?token=…`.
- `POST /auth/magic-link/verify {token, client}` → verify signature+age → issue normal token pair (same web cookie / mobile body split as `auth_login`).
- Optional auto-register on unknown email (product decision — default OFF).
- One-time use: after verify, `SET magic:used:{hash} 1 EX 900` in Redis; reject repeats.

## Files per layer (apps/api)
- `services/security.py`: `mint_magic_token` / `verify_magic_token` (copy the reset-token pair, different salt).
- `services/auth.py`: `start_magic_link`, `finish_magic_link` (lookup/create user → `issue_pair`).
- `routers/auth.py`: `auth_magic_link`, `auth_magic_link_verify` — rate limits copied from forgot-password.
- `tasks/email.py`: `send_magic_link_email` task.
- Web: `/magic` route reading `?token`, calling verify, then `markLoggedIn`. Mobile: deep link `appstarter://magic?token=…` handled in `(auth)` group.

## Migration
None (no schema change) unless auto-register adds columns.

## Test plan
Happy path issues working pair; expired token 401; reused token 401; unknown email still 200; monkeypatch `.delay` like `test_password_reset.py`.
