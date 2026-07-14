---
name: addon-oauth-social
description: Social login — Google (reference design, moved out of the base skeleton), plus Apple and GitHub variants. Server-side id_token verification, account linking by verified email.
---

# Add-on: Social OAuth (Google / Apple / GitHub)

## When to Use
Signup friction matters, or the product targets Google-workspace/GitHub-native users. Google is the reference; Apple is REQUIRED by App Store review if any other social login ships on iOS.

## Design (Google — reference)
- Clients obtain an **id_token** (web: Google Identity Services button; mobile: `expo-auth-session`), then `POST /auth/oauth/google {id_token, client}`.
- Server verifies the token with `google-auth` (`id_token.verify_oauth2_token`) — checks signature, audience (your client ids), issuer, expiry. NEVER trust client-decoded claims.
- Account rule: match by verified email → link (`oauth_accounts` row); else create user with `password_hash=""` and a `oauth_accounts` row `{provider, provider_account_id, user_id}` (unique on provider+id).
- Then `issue_pair` — same cookie/body split as password login. No new token machinery.
- Setup cost per project (why this is an add-on): GCP console project, OAuth consent screen, 3 client IDs (web, iOS, Android), redirect URIs. Env: `GOOGLE_CLIENT_ID_WEB/IOS/ANDROID`.

## Files per layer (apps/api)
- `models/oauth_account.py` (+ export in `models/__init__.py`).
- `schemas/auth.py`: `OAuthLoginRequest {id_token, client}`.
- `services/oauth.py`: `verify_google_id_token`, `login_or_link`.
- `routers/auth.py`: `auth_oauth_google` (rate limit like login).
- Web: GIS button on LoginPage → mutation. Mobile: `expo-auth-session/providers/google` → id_token → same mutation.

## Variants
- **Apple**: `POST /auth/oauth/apple` — verify JWS against Apple's JWKS (`pyjwt` + `PyJWKClient`); email only present on FIRST authorization — store it then. Requires Services ID + key from developer portal.
- **GitHub**: code-exchange flow server-side (`authlib` AsyncOAuth2Client) since GitHub has no id_token; fetch `/user/emails`, require a verified primary.

## Migration
`task makemigration -- "oauth accounts"` — new table only.

## Test plan
Mock the verifier (patch `services.oauth.verify_google_id_token`); new-user create, existing-email link, audience mismatch 401, unverified email 403; contracts regenerated.
