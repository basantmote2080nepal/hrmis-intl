---
name: addon-email-provider
description: Replace the dev console email backend with a real provider (Resend reference; SES variant) behind the existing EmailBackend protocol.
---

# Add-on: Real Email Provider

## When to Use
Before ANY real user needs a password-reset email. Prerequisite for [[addon-magic-link]].

## Design
- `app/emails/backend.py` already defines the `EmailBackend` protocol + `get_email_backend()` factory switched by `EMAIL_BACKEND` env. Add providers there — call sites (Celery tasks) never change.
- **Resend (reference)**: `httpx.post("https://api.resend.com/emails", …)` — sync httpx is fine, it runs inside Celery workers, not the event loop. Env: `EMAIL_BACKEND=resend`, `RESEND_API_KEY`, `EMAIL_FROM` (verified domain).
- **SES variant**: `boto3` `send_email`; env `AWS_*` + `EMAIL_BACKEND=ses`.
- Retries: `@celery_app.task(autoretry_for=(httpx.HTTPError,), retry_backoff=True, max_retries=5)` on the send tasks.
- HTML: add `body_html: str | None` to `EmailBackend.send`; templates via string constants first, jinja2 only when >3 templates exist (YAGNI).

## Files per layer (apps/api)
- `emails/backend.py`: `ResendEmailBackend`, factory branch, protocol extension.
- `config.py`: `resend_api_key: str = ""`.
- `tasks/email.py`: add retry decorators.
- `.env.example`: document `EMAIL_BACKEND=console|resend`, `RESEND_API_KEY`.
- render.yaml: `RESEND_API_KEY` env var (`sync: false`) on api + worker.

## Migration
None.

## Test plan
Unit: `ResendEmailBackend.send` with `httpx` mocked (respx) — payload shape, error raise. Factory returns console by default (existing tests keep passing). One task-level retry test with a failing mock.
