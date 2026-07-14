---
name: addon-gdpr-deletion
description: Account deactivation, data export, and GDPR/CCPA-compliant hard deletion with a grace period — the one sanctioned exception to the soft-delete rule.
---

# Add-on: GDPR/CCPA Account Deletion

## When to Use
EU/California users, app-store requirements (Apple REQUIRES in-app account deletion for any app with accounts), or a privacy-policy commitment.

## Design
Three tiers:
1. **Deactivate** (reversible): `is_active=false` + revoke all sessions (machinery exists — reuse `soft_delete_all_for_user`). Login blocked; data intact.
2. **Export** (GDPR Art. 20): Celery task collects the user's rows across domains into JSON, stores to a signed, expiring download (dev: file + signed URL via itsdangerous; prod: S3 presigned). Email when ready.
3. **Delete** (GDPR Art. 17): request → deactivate immediately + `deletion_requested_at` stamp → beat task hard-deletes after `DELETION_GRACE_DAYS` (default 30; user can cancel by logging back in… only if product chooses that rule — decide explicitly). Hard delete = actual `DELETE` cascades (the sanctioned exception to soft-delete) + anonymize rows that must survive (audit_log actor → tombstone UUID; invoices per legal retention).
- Password re-entry (or fresh login <5 min) required to request deletion.
- Registry pattern: each domain registers an exporter + eraser in `services/privacy.py`; adding a domain without registering both fails a unit test — deletion can't silently miss new tables.

## Files per layer
- api: `models/user.py` add `deletion_requested_at`; `services/privacy.py` (registry, export, erase), `routers/privacy.py` (`privacy_deactivate`, `privacy_export`, `privacy_delete_request`, `privacy_delete_cancel`), `tasks/privacy.py` (export task + purge beat entry).
- web/mobile: account-settings screens for all three actions with hard confirmations.

## Migration
`task makemigration -- "deletion requested at"`.

## Test plan
Deactivate revokes sessions + blocks login; export contains every registered domain's data for that user ONLY; purge respects grace period; post-purge: user gone, audit rows anonymized, FK cascades leave no orphans; registry-completeness test fails when a model lacks an eraser.
