---
name: addon-mfa-totp
description: Add TOTP two-factor authentication (authenticator apps) to the auth domain — enrollment with QR provisioning, login challenge step, recovery codes.
---

# Add-on: MFA (TOTP)

## When to Use
Product handles money, PII, or B2B tenants that demand 2FA. Skip for casual consumer apps until asked.

## Design
- `pyotp` for TOTP (RFC 6238, 30s window). Secret per user, encrypted at rest (pair with [[addon-pii-encryption]] or at minimum store base32 secret in a dedicated column).
- Login becomes two-step when MFA enabled: password ok → short-lived (5 min) `mfa_pending` JWT (`type: "mfa"`) → `POST /auth/mfa/verify {code}` → normal token pair.
- 10 single-use recovery codes, argon2-hashed in `mfa_recovery_codes` table.
- Rate-limit verify hard: `5/minute` per pending token.

## Files per layer (apps/api)
- `models/user.py`: add `mfa_secret: Mapped[str | None]`, `mfa_enabled: Mapped[bool]`; new `models/mfa_recovery_code.py`.
- `schemas/auth.py`: `MfaEnrollResponse {otpauth_url, secret}`, `MfaVerifyRequest {code}`; `TokenPair` gains nothing — pending state is its own token type.
- `services/security.py`: mint/verify the `mfa` token type (extend `TokenType`).
- `services/mfa.py`: enroll (generate secret + provisioning URI `pyotp.totp.TOTP(secret).provisioning_uri(email, issuer_name=app_name)`), verify (TOTP or recovery code), disable.
- `routers/auth.py`: `auth_mfa_enroll`, `auth_mfa_activate` (confirm first code), `auth_mfa_verify`, `auth_mfa_disable`; `auth_login` returns `{mfa_required: true, mfa_token}` when enabled.
- Web/mobile: challenge screen after login when `mfa_required`; QR display on enroll (web: render `otpauth_url` as QR; mobile: also offer copy-secret).

## Migration
`task makemigration -- "mfa columns and recovery codes"` — nullable columns, no backfill needed.

## Test plan
Enroll→activate happy path; wrong code 401; recovery code single-use (second attempt 401); login without code when enabled → `mfa_required`; rate limit on verify; `task contracts` regenerated.
